from uuid import uuid4
from app.sessions.models import LearningSession
from app.realtime.protocol import ClientEvent
from app.ai.orchestrator.service import Orchestrator

class SessionService:
    def __init__(self) -> None:
        self._sessions: dict[str, LearningSession] = {}
        self._orchestrator = Orchestrator()

    async def start(self, course_id: str, user_id: str) -> dict:
        session = LearningSession(id=str(uuid4()), course_id=course_id, user_id=user_id, status="active")
        self._sessions[session.id] = session
        return {"id": session.id, "course_id": course_id, "status": session.status}

    async def handle_event(self, session_id: str, event: ClientEvent) -> list[dict]:
        session = self._sessions[session_id]
        if event.type == "session.interrupt":
            session.active_generation_id = None
            return [{"type": "session.interrupted", "session_id": session_id, "payload": {}}]
        if event.type in {"user.text", "user.audio.finish"}:
            reply = await self._orchestrator.respond(session, event)
            return [reply]
        if event.type == "session.pause":
            session.status = "paused"
        elif event.type == "session.resume":
            session.status = "active"
        return [{"type": "session.state", "session_id": session_id, "payload": {"status": session.status}}]

    async def disconnect(self, session_id: str) -> None:
        # TODO: persist session checkpoint and close provider streams.
        return None
