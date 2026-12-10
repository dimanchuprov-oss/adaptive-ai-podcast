from uuid import uuid4
from app.courses.models import Course

class CourseService:
    def __init__(self) -> None:
        self._courses: dict[str, Course] = {}

    async def create(self, title: str, description: str = "") -> dict:
        course = Course(id=str(uuid4()), title=title, description=description)
        self._courses[course.id] = course
        return {"id": course.id, "title": course.title, "description": course.description, "status": course.status}

    async def list(self) -> list[dict]:
        return [{"id": c.id, "title": c.title, "description": c.description, "status": c.status} for c in self._courses.values()]
