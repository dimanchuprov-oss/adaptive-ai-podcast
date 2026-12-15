from datetime import date
from uuid import uuid4

from sqlalchemy import func, select

from app.db.models import CourseRow, SessionRow
from app.db.session import session_factory


class CourseService:
    def __init__(self) -> None:
        pass

    async def create(
        self,
        title: str,
        description: str = "",
        category: str = "Разработка",
        scheduled_date: date | None = None,
    ) -> dict:
        course = CourseRow(
            id=str(uuid4()),
            title=title,
            description=description,
            category=category,
            scheduled_date=scheduled_date,
        )
        async with session_factory() as db:
            db.add(course)
            await db.commit()
        return {
            "id": course.id,
            "title": course.title,
            "description": course.description,
            "category": course.category,
            "scheduled_date": course.scheduled_date.isoformat() if course.scheduled_date else None,
            "sessions_count": 0,
            "status": course.status,
        }

    async def list(self) -> list[dict]:
        session_counts = (
            select(
                SessionRow.course_id.label("course_id"),
                func.count(SessionRow.id).label("sessions_count"),
            )
            .group_by(SessionRow.course_id)
            .subquery()
        )
        async with session_factory() as db:
            result = await db.execute(
                select(
                    CourseRow,
                    func.coalesce(session_counts.c.sessions_count, 0).label("sessions_count"),
                )
                .outerjoin(session_counts, session_counts.c.course_id == CourseRow.id)
                .order_by(CourseRow.created_at.desc())
            )
            courses = result.all()
        return [
            {
                "id": course.id,
                "title": course.title,
                "description": course.description,
                "category": course.category,
                "scheduled_date": course.scheduled_date.isoformat() if course.scheduled_date else None,
                "sessions_count": sessions_count,
                "status": course.status,
            }
            for course, sessions_count in courses
        ]
