import asyncio

import httpx

from app.ai.providers.yandex import YandexSpeechKitSTTProvider
from app.assessments.service import AssessmentService
from app.db.session import init_db
from app.learning.plan import LearningPlanEngine
from app.sessions.service import SessionService


def test_learning_plan_adapts_on_misunderstanding_and_progresses_on_mastery():
    engine = LearningPlanEngine()
    plan = asyncio.run(engine.create("course-1"))

    assert plan.version == 1
    assert engine.progress_percent(plan) == 0
    assert engine.active_block(plan)["id"] == "intro"

    adapted = asyncio.run(engine.adapt(plan, {"understood": False, "reason": "Нужен пример"}))
    assert adapted.version == 2
    assert adapted.blocks[0]["id"].startswith("review-")
    assert adapted.blocks[0]["status"] == "active"
    assert adapted.blocks[1]["status"] == "pending"

    completed_review = asyncio.run(engine.adapt(adapted, {"understood": True}))
    assert completed_review.blocks[0]["status"] == "completed"
    assert completed_review.blocks[1]["status"] == "active"
    assert engine.progress_percent(completed_review) > 0


def test_assessment_service_evaluates_understanding():
    service = AssessmentService()
    q = asyncio.run(service.next_question("demo-course", "intro", "Введение"))
    assert "Введение" in q["text"]

    negative = asyncio.run(service.submit(q["id"], "Не понял(а) основной материал"))
    assert negative["correct"] is False

    positive = asyncio.run(service.submit(q["id"], "Всё понятно, готов(а) двигаться дальше"))
    assert positive["correct"] is True


def test_session_service_quiz_adapts_plan_and_progress(monkeypatch, tmp_path):
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    from app.core.config import settings
    from app.db import session as db_session
    from app.sessions import service as session_service_mod

    db_url = f"sqlite+aiosqlite:///{tmp_path / 'quiz_test.db'}"
    test_engine = create_async_engine(db_url, future=True)
    test_factory = async_sessionmaker(test_engine, expire_on_commit=False, class_=AsyncSession)

    monkeypatch.setattr(settings, "database_url", db_url)
    monkeypatch.setattr(db_session, "engine", test_engine)
    monkeypatch.setattr(db_session, "session_factory", test_factory)
    monkeypatch.setattr(session_service_mod, "session_factory", test_factory)

    async def run():
        await init_db()
        svc = SessionService()
        started = await svc.start("demo-course", "user-1")
        session_id = started["id"]

        progress_initial = await svc.get_progress(session_id)
        assert progress_initial["progress_percent"] == 0
        assert progress_initial["blocks"][0]["id"] == "intro"

        quiz = await svc.next_quiz(session_id)
        res_fail = await svc.submit_quiz_answer(session_id, quiz["id"], "Нужна повторная иллюстрация")
        assert res_fail["assessment"]["correct"] is False
        assert res_fail["plan"]["blocks"][0]["id"].startswith("review-")
        assert res_fail["assistant_reply"]["speaker_id"] == "alexander"

        quiz_review = await svc.next_quiz(session_id)
        res_pass = await svc.submit_quiz_answer(
            session_id,
            quiz_review["id"],
            "Всё понятно, готов(а) двигаться дальше",
        )
        assert res_pass["assessment"]["correct"] is True
        assert res_pass["plan"]["progress_percent"] > 0
        assert res_pass["assistant_reply"]["speaker_id"] == "ekaterina"
        await test_engine.dispose()

    asyncio.run(run())


def test_yandex_stt_uses_lpcm_for_browser_pcm(monkeypatch):
    captured: dict = {}

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"result": "Что такое граф?"}

    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            del args, kwargs

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            del args

        async def post(self, url: str, params: dict, headers: dict, content: bytes) -> FakeResponse:
            captured["url"] = url
            captured["params"] = params
            captured["headers"] = headers
            captured["content"] = content
            return FakeResponse()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)

    provider = YandexSpeechKitSTTProvider(
        api_key="test-key",
        folder_id="folder-1",
        endpoint="https://stt.api.cloud.yandex.net",
    )
    text = asyncio.run(provider.transcribe(b"\x00\x01\x02\x03", content_type="audio/lpcm"))

    assert text == "Что такое граф?"
    assert captured["params"]["format"] == "lpcm"
    assert captured["params"]["sampleRateHertz"] == "16000"
