from uuid import uuid4
from app.ai.providers.interfaces import LLMProvider
from app.ai.providers.stub import StubLLMProvider
from app.ai.rag.service import RAGService
from app.sessions.models import LearningSession
from app.realtime.protocol import ClientEvent

class Orchestrator:
    def __init__(self, llm: LLMProvider | None = None, rag: RAGService | None = None) -> None:
        self.llm = llm or StubLLMProvider()
        self.rag = rag or RAGService()

    async def respond(self, session: LearningSession, event: ClientEvent) -> dict:
        text = event.payload.get("text", "")
        context = await self.rag.retrieve(course_id=session.course_id, query=text)
        turn = await self.llm.generate(
            prompt=text,
            context=context,
            speaker_id="alexander",
        )
        generation_id = str(uuid4())
        session.active_generation_id = generation_id
        return {
            "type": "assistant.text.completed",
            "session_id": session.id,
            "generation_id": generation_id,
            "payload": {"speaker_id": turn.speaker_id, "text": turn.text, "citations": turn.citations},
        }
