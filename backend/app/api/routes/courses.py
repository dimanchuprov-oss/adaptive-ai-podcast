import logging
from datetime import date
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.courses.ingestion import MaterialIngestion
from app.courses.service import CourseService
from app.db.models import CourseRow, DocumentRow
from app.db.session import session_factory
from app.storage.object_store import ObjectStorageError, object_storage

router = APIRouter()
service = CourseService()
logger = logging.getLogger(__name__)

class CreateCourseRequest(BaseModel):
    title: str
    description: str = ""
    category: Literal["Маркетинг", "Аналитика", "Дизайн", "Разработка"] = "Разработка"
    scheduled_date: date | None = None

@router.post("")
async def create_course(request: CreateCourseRequest) -> dict:
    course = await service.create(
        title=request.title,
        description=request.description,
        category=request.category,
        scheduled_date=request.scheduled_date,
    )
    return course

@router.get("")
async def list_courses() -> list[dict]:
    return await service.list()


@router.post("/{course_id}/materials")
async def upload_material(
    course_id: str,
    file: Annotated[UploadFile, File()],
) -> dict:
    async with session_factory() as db:
        course = await db.get(CourseRow, course_id)
        if course is None:
            raise HTTPException(status_code=404, detail="Course not found")

    suffix = Path(file.filename or "material").suffix.lower()
    if suffix not in {".txt", ".md", ".pdf", ".docx"}:
        raise HTTPException(status_code=400, detail="Supported formats: TXT, MD, PDF, DOCX")

    content = await file.read(settings.max_upload_size_bytes + 1)
    if len(content) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File is larger than the {settings.max_upload_size_bytes}-byte limit",
        )
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    document_id = str(uuid4())
    object_key = f"courses/{course_id}/documents/{document_id}{suffix}"
    filename = file.filename or f"material{suffix}"
    content_type = file.content_type or "application/octet-stream"
    try:
        await object_storage.upload(object_key, content, content_type)
    except ObjectStorageError as exc:
        raise HTTPException(status_code=503, detail="Course file storage is unavailable") from exc

    try:
        async with session_factory() as db:
            db.add(DocumentRow(
                id=document_id,
                course_id=course_id,
                filename=filename,
                content_type=content_type,
                storage_path=object_key,
                status="processing",
            ))
            await db.commit()
    except SQLAlchemyError as exc:
        try:
            await object_storage.delete(object_key)
        except ObjectStorageError:
            logger.exception("Could not remove orphaned S3 object %s", object_key)
        raise HTTPException(status_code=500, detail="Could not save course material metadata") from exc

    try:
        result = await MaterialIngestion().ingest_bytes(
            course_id,
            document_id,
            content,
            suffix,
        )
    except Exception as exc:
        async with session_factory() as db:
            row = await db.get(DocumentRow, document_id)
            if row:
                row.status = "failed"
                await db.commit()
        logger.exception("Could not index uploaded course material %s", document_id)
        if isinstance(exc, ValueError):
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        raise HTTPException(status_code=500, detail="Could not index uploaded document") from exc
    return {
        "id": document_id,
        "course_id": course_id,
        "filename": filename,
        "status": result.status,
        "chunks": result.chunks,
    }
