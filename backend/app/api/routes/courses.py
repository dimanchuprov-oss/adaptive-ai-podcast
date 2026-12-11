from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, UploadFile, File, HTTPException
from pydantic import BaseModel

from app.courses.service import CourseService
from app.courses.ingestion import MaterialIngestion
from app.db.models import CourseRow, DocumentRow
from app.db.session import session_factory

router = APIRouter()
service = CourseService()

class CreateCourseRequest(BaseModel):
    title: str
    description: str = ""

@router.post("")
async def create_course(request: CreateCourseRequest) -> dict:
    course = await service.create(title=request.title, description=request.description)
    return course

@router.get("")
async def list_courses() -> list[dict]:
    return await service.list()


@router.post("/{course_id}/materials")
async def upload_material(course_id: str, file: UploadFile = File(...)) -> dict:
    async with session_factory() as db:
        course = await db.get(CourseRow, course_id)
        if course is None:
            raise HTTPException(status_code=404, detail="Course not found")

    suffix = Path(file.filename or "material").suffix.lower()
    if suffix not in {".txt", ".md", ".pdf", ".docx"}:
        raise HTTPException(status_code=400, detail="Supported formats: TXT, MD, PDF, DOCX")

    storage = Path("storage") / "courses" / course_id
    storage.mkdir(parents=True, exist_ok=True)
    document_id = str(uuid4())
    path = storage / f"{document_id}{suffix}"
    path.write_bytes(await file.read())

    async with session_factory() as db:
        db.add(DocumentRow(
            id=document_id,
            course_id=course_id,
            filename=file.filename or path.name,
            content_type=file.content_type or "application/octet-stream",
            storage_path=str(path),
            status="processing",
        ))
        await db.commit()

    result = await MaterialIngestion().ingest(course_id, document_id, str(path))
    return {
        "id": document_id,
        "course_id": course_id,
        "filename": file.filename,
        "status": result.status,
        "chunks": result.chunks,
    }
