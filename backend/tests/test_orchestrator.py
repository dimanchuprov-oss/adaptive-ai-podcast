import asyncio

import httpx
import pytest

from app.ai.orchestrator.service import NO_CONTEXT_REPLY, Orchestrator
from app.ai.providers.interfaces import LLMTurn
from app.core.errors import GenerationCancelled
from app.monitoring.usage import UsageGuard
from app.realtime.protocol import ClientEvent
from app.sessions.models import LearningSession


class FakeRAG:
    def __init__(self, items: list[dict]) -> None:
        self.items = items

    async def retrieve_course_material(self, course_id: str, limit: int = 8) -> list[dict]:
        del course_id
        return self.items[:limit]

    async def retrieve(self, course_id: str, query: str, limit: int = 5) -> list[dict]:
        del course_id, query, limit
        return self.items


class RecordingLLM:
    def __init__(self, reply: str = "Ответ модели") -> None:
        self.calls: list[dict] = []
        self.reply = reply

    async def generate(
        self,
        prompt: str,
        context: list[dict],
        speaker_id: str,
        history: list[dict[str, str]] | None = None,
        presenter_prompt: str = "",
        course_title: str = "",
    ) -> LLMTurn:
        self.calls.append({
            "prompt": prompt,
            "context": context,
            "speaker_id": speaker_id,
            "history": list(history or []),
            "presenter_prompt": presenter_prompt,
            "course_title": course_title,
        })
        return LLMTurn(
            speaker_id=speaker_id,
            text=self.reply,
            citations=[{"source_id": "doc-1", "locator": "страница 1"}],
            emotion="explaining" if speaker_id == "alexander" else "speaking",
            tokens_used=120,
            provider="yandex",
        )


class FailingLLM:
    async def generate(self, *args, **kwargs) -> LLMTurn:
        del args, kwargs
        raise httpx.ReadTimeout("YandexGPT timeout")


def test_orchestrator_passes_correct_speaker_prompt_and_history():
    rag = FakeRAG([{
        "source_id": "doc-1",
        "filename": "lecture.pdf",
        "locator": "страница 2",
        "text": "Граф задаёт топологию карты высот.",
        "context_text": "Граф задаёт топологию карты высот.",
    }])
    llm = RecordingLLM()
    orchestrator = Orchestrator(llm=llm, rag=rag)
    session = LearningSession(
        id="sess-1",
        course_id="course-1",
        user_id="user-1",
        course_title="Процедурная генерация рельефа",
    )

    first = asyncio.run(orchestrator.respond(
        session,
        ClientEvent(type="user.text", payload={"text": "Как работает граф?"}),
    ))
    second = asyncio.run(orchestrator.respond(
        session,
        ClientEvent(type="user.text", payload={"text": "А дальше?"}),
    ))

    assert first["payload"]["speaker_id"] == "ekaterina"
    assert llm.calls[0]["speaker_id"] == "ekaterina"
    assert "Модератор" in llm.calls[0]["presenter_prompt"]
    assert llm.calls[0]["course_title"] == "Процедурная генерация рельефа"

    assert second["payload"]["speaker_id"] == "ekaterina"
    assert llm.calls[1]["speaker_id"] == "ekaterina"
    assert "Модератор" in llm.calls[1]["presenter_prompt"]
    assert len(llm.calls[1]["history"]) == 2
    assert session.usage_guard.spent > 0


def test_lesson_opening_is_structured_and_delivered_by_alexander():
    context = [
        {
            "source_id": "doc-1",
            "filename": "lecture.pdf",
            "locator": "страница 1",
            "text": "Проект решает задачу автоматического контроля деталей.",
            "context_text": "Проект решает задачу автоматического контроля деталей.",
        },
        {
            "source_id": "doc-1",
            "filename": "lecture.pdf",
            "locator": "страница 2",
            "text": "Скан сравнивается с эталонной 3D-моделью.",
            "context_text": "Скан сравнивается с эталонной 3D-моделью.",
        },
    ]
    rag = FakeRAG(context)
    llm = RecordingLLM("Сначала обсудим задачу, затем решение и его результаты.")
    orchestrator = Orchestrator(llm=llm, rag=rag)
    session = LearningSession(
        id="lesson-1",
        course_id="course-1",
        user_id="user-1",
        course_title="Контроль качества",
    )

    reply = asyncio.run(orchestrator.respond(
        session,
        ClientEvent(type="lesson.start", payload={}),
    ))

    assert reply["payload"]["speaker_id"] == "alexander"
    assert reply["payload"]["citations"]
    assert llm.calls[0]["speaker_id"] == "alexander"
    assert "цель" in llm.calls[0]["prompt"]
    assert "ключевые идеи" in llm.calls[0]["prompt"]
    assert "итог" in llm.calls[0]["prompt"]
    assert llm.calls[0]["context"] == context
    assert llm.calls[0]["history"] == []
    assert session.history == [{"role": "assistant", "text": llm.reply}]


def test_orchestrator_returns_refusal_without_calling_llm_when_rag_empty():
    llm = RecordingLLM()
    orchestrator = Orchestrator(llm=llm, rag=FakeRAG([]))
    session = LearningSession(id="sess-2", course_id="course-1", user_id="user-1")

    reply = asyncio.run(orchestrator.respond(
        session,
        ClientEvent(type="user.text", payload={"text": "Рецепт пиццы?"}),
    ))

    assert llm.calls == []
    assert reply["payload"]["text"] == NO_CONTEXT_REPLY
    assert reply["payload"]["citations"] == []
    assert reply["payload"]["provider"] == "rag_guard"


def test_orchestrator_surfaces_llm_error_and_budget_exhaustion():
    rag = FakeRAG([{
        "source_id": "doc-1",
        "filename": "lecture.pdf",
        "locator": "страница 1",
        "text": "Трёхцветный граф определяет хребты и долины.",
    }])
    orchestrator = Orchestrator(llm=FailingLLM(), rag=rag)
    session = LearningSession(id="sess-3", course_id="course-1", user_id="user-1")

    with pytest.raises(httpx.ReadTimeout):
        asyncio.run(orchestrator.respond(
            session,
            ClientEvent(type="user.text", payload={"text": "Что определяет граф?"}),
        ))

    llm = RecordingLLM()
    budget_orchestrator = Orchestrator(llm=llm, rag=rag)
    session.usage_guard = UsageGuard(budget=0.0)
    with pytest.raises(RuntimeError, match="AI session budget exhausted"):
        asyncio.run(budget_orchestrator.respond(
            session,
            ClientEvent(type="user.text", payload={"text": "Что определяет граф?"}),
        ))
    assert llm.calls == []


def test_orchestrator_raises_generation_cancelled_for_interrupted_id():
    orchestrator = Orchestrator(llm=RecordingLLM(), rag=FakeRAG([]))
    session = LearningSession(id="sess-4", course_id="course-1", user_id="user-1")
    session.cancelled_generation_ids.add("gen-old")

    with pytest.raises(GenerationCancelled):
        asyncio.run(orchestrator.respond(
            session,
            ClientEvent(type="user.text", payload={"text": "Вопрос"}),
            generation_id="gen-old",
        ))


def test_orchestrator_reuses_last_context_on_short_followup():
    class SequentialRAG:
        def __init__(self) -> None:
            self.calls = 0

        async def retrieve(self, course_id: str, query: str, limit: int = 5) -> list[dict]:
            del course_id, query, limit
            self.calls += 1
            if self.calls == 1:
                return [{
                    "source_id": "doc-1",
                    "filename": "lecture.pdf",
                    "locator": "страница 1",
                    "text": "Трёхцветный граф задаёт области высот.",
                }]
            return []

    llm = RecordingLLM("Это значит, что граф делит карту на зоны.")
    orchestrator = Orchestrator(llm=llm, rag=SequentialRAG())
    session = LearningSession(id="sess-5", course_id="course-1", user_id="user-1")

    first = asyncio.run(orchestrator.respond(
        session,
        ClientEvent(type="user.text", payload={"text": "Что такое трёхцветный граф?"}),
    ))
    followup = asyncio.run(orchestrator.respond(
        session,
        ClientEvent(type="user.text", payload={"text": "Объясни проще"}),
    ))

    assert first["payload"]["citations"]
    assert followup["payload"]["text"] == "Это значит, что граф делит карту на зоны."
    assert len(llm.calls) == 2


def test_orchestrator_uses_course_material_fallback_for_voice_input_mode():
    class EmptySearchRAG:
        def __init__(self) -> None:
            self.course_calls = 0

        async def retrieve(self, course_id: str, query: str, limit: int = 5) -> list[dict]:
            del course_id, query, limit
            return []

        async def retrieve_course_material(self, course_id: str, limit: int = 8) -> list[dict]:
            del course_id, limit
            self.course_calls += 1
            return [{
                "source_id": "doc-1",
                "filename": "notes.docx",
                "locator": "документ",
                "text": "Фишинг маскируется под рассылку отдела кадров.",
            }]

    rag = EmptySearchRAG()
    llm = RecordingLLM("Фишинг часто маскируется под письма отдела кадров.")
    orchestrator = Orchestrator(llm=llm, rag=rag)
    session = LearningSession(id="sess-voice", course_id="course-1", user_id="user-1")

    reply = asyncio.run(orchestrator.respond(
        session,
        ClientEvent(type="user.text", payload={"text": "расскажи про фишнг", "input_mode": "voice"}),
    ))

    assert rag.course_calls == 1
    assert reply["payload"]["speaker_id"] == "ekaterina"
    assert reply["payload"]["citations"]
    assert len(llm.calls) == 1
