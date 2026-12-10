from fastapi import APIRouter
from pydantic import BaseModel
from app.courses.service import CourseService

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
