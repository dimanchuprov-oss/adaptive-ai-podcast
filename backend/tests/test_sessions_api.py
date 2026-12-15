from io import BytesIO

from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.ai.providers.stub import StubLLMProvider
from app.ai.rag import service as rag_service_mod
from app.api.routes import courses as courses_route
from app.api.routes import sessions as sessions_route
from app.core.config import settings
from app.courses import ingestion as ingestion_mod
from app.courses import service as course_service_mod
from app.db import session as db_session
from app.main import app
from app.sessions import service as session_service_mod
from app.sessions.service import SessionService
from app.storage.object_store import LocalObjectStorage


def test_end_to_end_course_upload_session_ws_interrupt_and_quiz(monkeypatch, tmp_path):
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'e2e.db'}"
    test_engine = create_async_engine(db_url, future=True)
    test_factory = async_sessionmaker(test_engine, expire_on_commit=False, class_=AsyncSession)
    local_store = LocalObjectStorage(tmp_path / "course-materials")

    monkeypatch.setattr(settings, "database_url", db_url)
    monkeypatch.setattr(db_session, "engine", test_engine)
    monkeypatch.setattr(db_session, "session_factory", test_factory)
    monkeypatch.setattr(courses_route, "session_factory", test_factory)
    monkeypatch.setattr(course_service_mod, "session_factory", test_factory)
    monkeypatch.setattr(ingestion_mod, "session_factory", test_factory)
    monkeypatch.setattr(rag_service_mod, "session_factory", test_factory)
    monkeypatch.setattr(session_service_mod, "session_factory", test_factory)
    monkeypatch.setattr(courses_route, "object_storage", local_store)
    monkeypatch.setattr("app.main.object_storage", local_store)

    fresh_session_service = SessionService()
    fresh_session_service._orchestrator.llm = StubLLMProvider()
    monkeypatch.setattr(sessions_route, "service", fresh_session_service)

    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"

        created = client.post("/api/courses", json={
            "title": "Графы и рельеф",
            "description": "Тестовый курс",
            "category": "Разработка",
            "scheduled_date": "2026-12-18",
        })
        assert created.status_code == 200
        course_id = created.json()["id"]
        assert created.json()["scheduled_date"] == "2026-12-18"

        document = Document()
        document.add_paragraph("Трёхцветный граф задаёт рельеф карты высот.")
        file_content = BytesIO()
        document.save(file_content)
        uploaded = client.post(
            f"/api/courses/{course_id}/materials",
            files={"file": (
                "notes.docx",
                file_content.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )},
        )
        assert uploaded.status_code == 200
        assert uploaded.json()["chunks"] == 1
        object_key = f"courses/{course_id}/documents/{uploaded.json()['id']}.docx"
        assert (tmp_path / "course-materials" / object_key).is_file()
        assert uploaded.json()["status"] == "ready"

        session_resp = client.post("/api/sessions", json={"course_id": course_id})
        assert session_resp.status_code == 200
        session_id = session_resp.json()["id"]
        listed_course = next(
            row for row in client.get("/api/courses").json() if row["id"] == course_id
        )
        assert listed_course["scheduled_date"] == "2026-12-18"
        assert listed_course["sessions_count"] == 1

        with client.websocket_connect("/api/sessions/missing-session/ws") as bad_ws:
            err = bad_ws.receive_json()
            assert err["type"] == "session.error"

        with client.websocket_connect(f"/api/sessions/{session_id}/ws") as ws:
            connected = ws.receive_json()
            assert connected["type"] == "session.state"
            assert connected["payload"]["status"] == "connected"

            opening_state = ws.receive_json()
            assert opening_state["type"] == "session.state"
            assert opening_state["payload"]["status"] == "thinking"
            opening = ws.receive_json()
            assert opening["type"] == "assistant.text.completed"
            assert opening["generation_id"] == opening_state["generation_id"]
            assert opening["payload"]["speaker_id"] == "alexander"
            assert opening["payload"]["citations"][0]["filename"] == "notes.docx"
            assert "Трёхцветный граф" in opening["payload"]["text"]

            ws.send_json({
                "type": "user.text",
                "session_id": session_id,
                "payload": {"text": "Что задаёт трёхцветный граф?"},
            })
            thinking = ws.receive_json()
            assert thinking["type"] == "session.state"
            assert thinking["payload"]["status"] == "thinking"
            gen_id = thinking["generation_id"]

            reply = ws.receive_json()
            assert reply["type"] == "assistant.text.completed"
            assert reply["generation_id"] == gen_id
            assert reply["payload"]["speaker_id"] == "ekaterina"
            assert reply["payload"]["citations"][0]["filename"] == "notes.docx"
            assert "Трёхцветный граф" in reply["payload"]["text"]

            ws.send_json({
                "type": "session.interrupt",
                "session_id": session_id,
                "generation_id": gen_id,
                "payload": {},
            })
            interrupted = ws.receive_json()
            assert interrupted["type"] == "session.interrupted"
            assert interrupted["generation_id"] == gen_id

            ws.send_json({"type": "session.pause", "session_id": session_id, "payload": {}})
            paused = ws.receive_json()
            assert paused["payload"]["status"] == "paused"

        quiz = client.get(f"/api/sessions/{session_id}/quiz").json()
        assert quiz["block_id"] == "intro"

        answer_res = client.post(
            f"/api/sessions/{session_id}/quiz/answers",
            json={"question_id": quiz["id"], "answer": "Всё понятно, готов(а) двигаться дальше"},
        ).json()
        assert answer_res["assessment"]["correct"] is True
        assert answer_res["plan"]["progress_percent"] > 0

        progress = client.get(f"/api/sessions/{session_id}/progress").json()
        assert progress["progress_percent"] == answer_res["plan"]["progress_percent"]
