import logging
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

import httpx

from app.ai.providers.interfaces import LLMProvider
from app.ai.providers.stub import StubLLMProvider
from app.ai.providers.yandex import YandexGPTProvider
from app.ai.rag.service import RAGService, _tokens
from app.avatars.catalog import AVATARS
from app.core.config import settings
from app.core.errors import GenerationCancelled
from app.monitoring.usage import UsageRecord
from app.realtime.protocol import ClientEvent
from app.sessions.models import LearningSession

logger = logging.getLogger(__name__)
APP_ROOT = Path(__file__).resolve().parents[2]
NO_CONTEXT_REPLY = (
    "В загруженных материалах курса нет подтверждённого фрагмента по этому вопросу. "
    "Уточните формулировку или загрузите релевантный документ."
)
LESSON_OPENING_PROMPT = (
    "Начни занятие по курсу «{course_title}» и сразу расскажи материал от лица Александра. "
    "Составь связный структурированный мини-доклад строго по предоставленным фрагментам: "
    "сначала обозначь тему и цель, затем объясни главную задачу, последовательно раскрой "
    "ключевые идеи и подтверждённые примеры или результаты, в конце подведи итог и предложи "
    "слушателю задавать вопросы. Это устное объяснение на 5–7 коротких предложений, а не "
    "перечень пунктов. Не добавляй факты, которых нет в материалах."
)


@lru_cache(maxsize=8)
def _load_presenter_prompt(speaker_id: str) -> str:
    avatar = AVATARS.get(speaker_id)
    if not avatar:
        return ""
    prompt_path = APP_ROOT / avatar["prompt_ref"]
    if prompt_path.is_file():
        return prompt_path.read_text(encoding="utf-8").strip()
    return ""


def _estimate_cost(tokens: int) -> float:
    if tokens <= 0:
        return 0.01
    return round(max(0.002, (tokens / 1000.0) * 0.2), 6)


class Orchestrator:
    def __init__(self, llm: LLMProvider | None = None, rag: RAGService | None = None) -> None:
        self._fallback_llm = StubLLMProvider()
        if llm is not None:
            self.llm = llm
        elif settings.llm_provider == "yandex":
            self.llm = YandexGPTProvider(
                settings.yandex_api_key,
                settings.yandex_gpt_model_uri,
                settings.yandex_cloud_folder_id,
                settings.yandex_iam_token,
            )
        else:
            self.llm = StubLLMProvider()
        self.rag = rag or RAGService()

    @staticmethod
    def select_speaker(session: LearningSession, event_type: str = "user.text") -> str:
        del session
        return "alexander" if event_type == "lesson.start" else "ekaterina"

    @staticmethod
    def _ensure_active(session: LearningSession, generation_id: str) -> None:
        if generation_id in session.cancelled_generation_ids:
            raise GenerationCancelled(f"Generation {generation_id} was cancelled")
        if session.active_generation_id and session.active_generation_id != generation_id:
            raise GenerationCancelled(f"Generation {generation_id} is stale")

    async def respond(
        self,
        session: LearningSession,
        event: ClientEvent,
        generation_id: str | None = None,
    ) -> dict:
        is_lesson_opening = event.type == "lesson.start"
        text = (
            LESSON_OPENING_PROMPT.format(course_title=session.course_title or "текущий курс")
            if is_lesson_opening
            else str(event.payload.get("text", "")).strip()
        )
        gen_id = generation_id or str(uuid4())
        if generation_id is None:
            session.active_generation_id = gen_id

        self._ensure_active(session, gen_id)
        speaker_id = self.select_speaker(session, event.type)

        if is_lesson_opening:
            context = await self.rag.retrieve_course_material(course_id=session.course_id)
        else:
            context = await self.rag.retrieve(course_id=session.course_id, query=text)
        self._ensure_active(session, gen_id)

        if not context and session.last_context and len(_tokens(text)) <= 4:
            context = session.last_context

        if not context:
            session.turn_count += 1
            if not is_lesson_opening:
                session.history.append({"role": "user", "text": text})
            session.history.append({"role": "assistant", "text": NO_CONTEXT_REPLY})
            session.history = session.history[-10:]
            return {
                "type": "assistant.text.completed",
                "session_id": session.id,
                "generation_id": gen_id,
                "payload": {
                    "speaker_id": speaker_id,
                    "text": NO_CONTEXT_REPLY,
                    "citations": [],
                    "emotion": "serious",
                    "provider": "rag_guard",
                    "fallback": False,
                },
            }

        presenter_prompt = _load_presenter_prompt(speaker_id)
        is_fallback = False

        if not session.usage_guard.can_spend(0.01):
            logger.warning("Session %s AI budget exhausted; falling back to stub", session.id)
            turn = await self._fallback_llm.generate(
                prompt=text,
                context=context,
                speaker_id=speaker_id,
                history=session.history,
                presenter_prompt=presenter_prompt,
                course_title=session.course_title,
            )
            is_fallback = True
        else:
            try:
                turn = await self.llm.generate(
                    prompt=text,
                    context=context,
                    speaker_id=speaker_id,
                    history=session.history,
                    presenter_prompt=presenter_prompt,
                    course_title=session.course_title,
                )
            except (httpx.HTTPError, httpx.TimeoutException, ValueError, KeyError, RuntimeError) as exc:
                logger.warning(
                    "LLM provider failed for session %s (generation %s): %s; using stub fallback",
                    session.id,
                    gen_id,
                    exc,
                )
                turn = await self._fallback_llm.generate(
                    prompt=text,
                    context=context,
                    speaker_id=speaker_id,
                    history=session.history,
                    presenter_prompt=presenter_prompt,
                    course_title=session.course_title,
                )
                is_fallback = True

        self._ensure_active(session, gen_id)

        if turn.citations:
            session.last_context = context

        if turn.provider != "stub":
            cost = _estimate_cost(turn.tokens_used)
            session.usage_guard.record(
                UsageRecord(
                    provider=turn.provider,
                    operation="llm.completion",
                    tokens=turn.tokens_used,
                    estimated_cost=cost,
                ),
                cost=cost,
            )

        session.turn_count += 1
        if not is_lesson_opening:
            session.history.append({"role": "user", "text": text})
        session.history.append({"role": "assistant", "text": turn.text})
        session.history = session.history[-10:]

        return {
            "type": "assistant.text.completed",
            "session_id": session.id,
            "generation_id": gen_id,
            "payload": {
                "speaker_id": speaker_id,
                "text": turn.text,
                "citations": turn.citations,
                "emotion": turn.emotion,
                "provider": turn.provider,
                "fallback": is_fallback,
            },
        }
