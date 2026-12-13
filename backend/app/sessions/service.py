from uuid import uuid4

from app.ai.orchestrator.service import Orchestrator
from app.assessments.service import AssessmentService
from app.core.errors import GenerationCancelled
from app.db.models import CourseRow, SessionRow
from app.db.session import session_factory
from app.learning.plan import LearningPlanEngine
from app.realtime.protocol import ClientEvent
from app.sessions.models import LearningSession


class SessionService:
    def __init__(
        self,
        orchestrator: Orchestrator | None = None,
        plan_engine: LearningPlanEngine | None = None,
        assessment_service: AssessmentService | None = None,
    ) -> None:
        self._sessions: dict[str, LearningSession] = {}
        self._orchestrator = orchestrator or Orchestrator()
        self._plan_engine = plan_engine or LearningPlanEngine()
        self._assessments = assessment_service or AssessmentService()

    async def start(self, course_id: str, user_id: str) -> dict:
        async with session_factory() as db:
            course = await db.get(CourseRow, course_id)
            if course is None:
                raise KeyError("Course not found")

        plan = await self._plan_engine.create(course_id)
        session = LearningSession(
            id=str(uuid4()),
            course_id=course_id,
            user_id=user_id,
            status="active",
            course_title=course.title,
            plan_version=plan.version,
            plan=plan,
        )
        self._sessions[session.id] = session
        async with session_factory() as db:
            db.add(SessionRow(
                id=session.id,
                course_id=course_id,
                user_id=user_id,
                status="active",
                plan_version=plan.version,
                turn_count=0,
            ))
            await db.commit()
        return {"id": session.id, "course_id": course_id, "status": session.status}

    async def _get_or_load(self, session_id: str) -> LearningSession:
        session = self._sessions.get(session_id)
        if session is not None:
            if session.plan is None:
                session.plan = await self._plan_engine.create(session.course_id)
            return session

        async with session_factory() as db:
            row = await db.get(SessionRow, session_id)
            if row is None:
                raise KeyError("Session not found")
            course = await db.get(CourseRow, row.course_id)
            course_title = course.title if course else ""

        plan = await self._plan_engine.create(row.course_id)
        plan.version = row.plan_version
        session = LearningSession(
            id=row.id,
            course_id=row.course_id,
            user_id=row.user_id,
            status=row.status,
            course_title=course_title,
            active_generation_id=row.active_generation_id,
            plan_version=row.plan_version,
            plan=plan,
            turn_count=row.turn_count,
        )
        self._sessions[session.id] = session
        return session

    async def get_progress(self, session_id: str) -> dict:
        session = await self._get_or_load(session_id)
        assert session.plan is not None
        return {
            "session_id": session.id,
            "course_id": session.course_id,
            "status": session.status,
            "plan_version": session.plan.version,
            "turn_count": session.turn_count,
            "progress_percent": self._plan_engine.progress_percent(session.plan),
            "blocks": session.plan.blocks,
            "quiz_attempts": session.quiz_attempts,
        }

    async def next_quiz(self, session_id: str) -> dict:
        session = await self._get_or_load(session_id)
        assert session.plan is not None
        block = self._plan_engine.active_block(session.plan)
        return await self._assessments.next_question(
            session.course_id,
            str(block["id"]),
            str(block.get("title", "")),
        )

    async def submit_quiz_answer(self, session_id: str, question_id: str, answer: str) -> dict:
        session = await self._get_or_load(session_id)
        assert session.plan is not None
        assessment = await self._assessments.submit(question_id, answer)
        understood = bool(assessment["correct"])
        session.plan = await self._plan_engine.adapt(
            session.plan,
            {
                "understood": understood,
                "reason": "Дополнительный разбор по итогам мини-теста",
            },
        )
        session.plan_version = session.plan.version
        session.quiz_attempts.append({
            "question_id": question_id,
            "answer": answer,
            "correct": understood,
            "plan_version": session.plan.version,
        })
        async with session_factory() as db:
            row = await db.get(SessionRow, session_id)
            if row:
                row.plan_version = session.plan_version
                await db.commit()

        next_block = self._plan_engine.active_block(session.plan)
        if understood:
            speaker_id = "ekaterina"
            emotion = "smile"
            reply_text = (
                f"Отлично, материал усвоен! Следующий этап: «{next_block.get('title', next_block['id'])}». "
                "Задавайте вопросы по этой теме, и мы разберём её подробнее."
            )
        else:
            speaker_id = "alexander"
            emotion = "explaining"
            reply_text = (
                "Хорошо, давайте закрепим этот момент ещё раз с другого ракурса. "
                "Уточните, какая именно часть вызывает вопросы, и я приведу конкретный пример из материалов."
            )

        return {
            "assessment": assessment,
            "plan": {
                "version": session.plan.version,
                "blocks": session.plan.blocks,
                "progress_percent": self._plan_engine.progress_percent(session.plan),
            },
            "assistant_reply": {
                "speaker_id": speaker_id,
                "text": reply_text,
                "emotion": emotion,
            },
        }

    async def begin_generation(self, session_id: str) -> str:
        session = await self._get_or_load(session_id)
        if session.active_generation_id:
            session.cancelled_generation_ids.add(session.active_generation_id)
        generation_id = str(uuid4())
        session.active_generation_id = generation_id
        async with session_factory() as db:
            row = await db.get(SessionRow, session_id)
            if row:
                row.active_generation_id = generation_id
                await db.commit()
        return generation_id

    async def is_generation_active(self, session_id: str, generation_id: str) -> bool:
        session = self._sessions.get(session_id)
        if session is None:
            return False
        return (
            session.active_generation_id == generation_id
            and generation_id not in session.cancelled_generation_ids
        )

    async def interrupt(self, session_id: str, generation_id: str | None = None) -> dict:
        session = await self._get_or_load(session_id)
        cancelled_id = generation_id or session.active_generation_id
        if session.active_generation_id:
            session.cancelled_generation_ids.add(session.active_generation_id)
        if generation_id:
            session.cancelled_generation_ids.add(generation_id)
        session.active_generation_id = None
        async with session_factory() as db:
            row = await db.get(SessionRow, session_id)
            if row:
                row.active_generation_id = None
                await db.commit()
        return {
            "type": "session.interrupted",
            "session_id": session_id,
            "generation_id": cancelled_id,
            "payload": {},
        }

    async def generate_reply(
        self,
        session_id: str,
        event: ClientEvent,
        generation_id: str | None = None,
    ) -> dict | None:
        session = await self._get_or_load(session_id)
        gen_id = generation_id or await self.begin_generation(session_id)
        try:
            reply = await self._orchestrator.respond(session, event, generation_id=gen_id)
        except GenerationCancelled:
            return None

        if not await self.is_generation_active(session_id, gen_id):
            return None

        async with session_factory() as db:
            row = await db.get(SessionRow, session_id)
            if row:
                row.turn_count = session.turn_count
                row.active_generation_id = session.active_generation_id
                await db.commit()
        return reply

    async def handle_event(self, session_id: str, event: ClientEvent) -> list[dict]:
        session = await self._get_or_load(session_id)
        if event.type == "session.interrupt":
            return [await self.interrupt(session_id, event.generation_id)]
        if event.type in {"user.text", "user.audio.finish"}:
            reply = await self.generate_reply(session_id, event)
            return [reply] if reply is not None else []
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
        session = self._sessions.get(session_id)
        if session and session.active_generation_id:
            session.cancelled_generation_ids.add(session.active_generation_id)
            session.active_generation_id = None
