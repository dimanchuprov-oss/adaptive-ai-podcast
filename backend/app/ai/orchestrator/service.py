from uuid import uuid4
from app.ai.providers.interfaces import LLMProvider
from app.ai.providers.stub import StubLLMProvider
from app.ai.providers.yandex import YandexGPTProvider
from app.ai.rag.service import RAGService
from app.core.config import settings
from app.sessions.models import LearningSession
from app.realtime.protocol import ClientEvent

class Orchestrator:
    def __init__(self, llm: LLMProvider | None = None, rag: RAGService | None = None) -> None:
        if llm is not None:
            self.llm = llm
        elif settings.llm_provider == "yandex":
            self.llm = YandexGPTProvider(
                settings.yandex_api_key,
                settings.yandex_gpt_model_uri,
                settings.yandex_cloud_folder_id,
            )
        else:
            self.llm = StubLLMProvider()
        self.rag = rag or RAGService()

    async def respond(self, session: LearningSession, event: ClientEvent) -> dict:
        text = event.payload.get("text", "")
        context = await self.rag.retrieve(course_id=session.course_id, query=text)
        if not context:
            return {
                "type": "assistant.text.completed",
                "session_id": session.id,
                "generation_id": str(uuid4()),
                "payload": {
                    "speaker_id": "ekaterina" if session.turn_count % 2 == 0 else "alexander",
                    "text": "В загруженных материалах курса нет подтверждённого фрагмента по этому вопросу. Уточните формулировку или загрузите релевантный документ.",
                    "citations": [],
                },
            }
        turn = await self.llm.generate(
            prompt=text,
            context=context,
            speaker_id="alexander",
        )
        generation_id = str(uuid4())
        session.active_generation_id = generation_id
        session.turn_count += 1
        return {
            "type": "assistant.text.completed",
            "session_id": session.id,
            "generation_id": generation_id,
            "payload": {
                "speaker_id": "ekaterina" if session.turn_count % 2 == 0 else "alexander",
                "text": turn.text,
                "citations": turn.citations,
            },
        }
