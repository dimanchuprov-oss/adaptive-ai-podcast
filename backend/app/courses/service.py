from uuid import uuid4

from sqlalchemy import select

from app.db.models import CourseRow
from app.db.session import session_factory


class CourseService:
    def __init__(self) -> None:
        pass

    async def create(
        self,
        title: str,
        description: str = "",
        category: str = "Разработка",
    ) -> dict:
        course = CourseRow(
            id=str(uuid4()),
            title=title,
            description=description,
            category=category,
        )
        async with session_factory() as db:
            db.add(course)
            await db.commit()
        return {
            "id": course.id,
            "title": course.title,
            "description": course.description,
            "category": course.category,
            "status": course.status,
        }

    async def list(self) -> list[dict]:
        async with session_factory() as db:
            result = await db.execute(select(CourseRow).order_by(CourseRow.created_at.desc()))
            courses = result.scalars().all()
        return [
            {
                "id": course.id,
                "title": course.title,
                "description": course.description,
                "category": course.category,
                "status": course.status,
            }
            for course in courses
        ]
