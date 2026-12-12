from uuid import uuid4

from sqlalchemy import select

from app.db.models import CourseRow, SessionRow
from app.db.session import session_factory
from app.sessions.models import LearningSession
from app.realtime.protocol import ClientEvent
from app.ai.orchestrator.service import Orchestrator

class SessionService:
    def __init__(self) -> None:
        self._sessions: dict[str, LearningSession] = {}
        self._orchestrator = Orchestrator()

    async def start(self, course_id: str, user_id: str) -> dict:
        async with session_factory() as db:
            course = await db.get(CourseRow, course_id)
            if course is None:
                raise KeyError("Course not found")

        session = LearningSession(id=str(uuid4()), course_id=course_id, user_id=user_id, status="active")
        self._sessions[session.id] = session
        async with session_factory() as db:
            db.add(SessionRow(id=session.id, course_id=course_id, user_id=user_id, status="active", turn_count=0))
            await db.commit()
        return {"id": session.id, "course_id": course_id, "status": session.status}

    async def handle_event(self, session_id: str, event: ClientEvent) -> list[dict]:
        session = self._sessions.get(session_id)
        if session is None:
            async with session_factory() as db:
                row = await db.get(SessionRow, session_id)
            if row is None:
                raise KeyError("Session not found")
            session = LearningSession(
                id=row.id,
                course_id=row.course_id,
                user_id=row.user_id,
                status=row.status,
                active_generation_id=row.active_generation_id,
                plan_version=row.plan_version,
                turn_count=row.turn_count,
            )
            self._sessions[session.id] = session
        if event.type == "session.interrupt":
            session.active_generation_id = None
            async with session_factory() as db:
                row = await db.get(SessionRow, session_id)
                if row:
                    row.active_generation_id = None
                    await db.commit()
            return [{"type": "session.interrupted", "session_id": session_id, "payload": {}}]
        if event.type in {"user.text", "user.audio.finish"}:
            reply = await self._orchestrator.respond(session, event)
            async with session_factory() as db:
                row = await db.get(SessionRow, session_id)
                if row:
                    row.turn_count = session.turn_count
                    row.active_generation_id = session.active_generation_id
                    await db.commit()
            return [reply]
        if event.type == "session.pause":
            session.status = "paused"
        elif event.type == "session.resume":
            session.status = "active"

        async with session_factory() as db:
            row = await db.get(SessionRow, session_id)
            if row:
                row.status = session.status
                await db.commit()
        return [{"type": "session.state", "session_id": session_id, "payload": {"status": session.status}}]

    async def disconnect(self, session_id: str) -> None:
        # TODO: persist session checkpoint and close provider streams.
        return None
