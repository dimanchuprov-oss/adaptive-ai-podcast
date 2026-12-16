import asyncio
import logging
from contextlib import suppress

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from app.realtime.protocol import ClientEvent
from app.sessions.service import SessionService

logger = logging.getLogger(__name__)
router = APIRouter()
service = SessionService()


class StartSessionRequest(BaseModel):
    course_id: str


class QuizAnswerRequest(BaseModel):
    question_id: str
    answer: str


@router.post("")
async def start_session(request: StartSessionRequest) -> dict:
    try:
        return await service.start(course_id=request.course_id, user_id="demo-user")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{session_id}/progress")
async def get_session_progress(session_id: str) -> dict:
    try:
        return await service.get_progress(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{session_id}/quiz")
async def get_session_quiz(session_id: str) -> dict:
    try:
        return await service.next_quiz(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{session_id}/quiz/answers")
async def submit_session_quiz_answer(session_id: str, request: QuizAnswerRequest) -> dict:
    try:
        return await service.submit_quiz_answer(session_id, request.question_id, request.answer)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.websocket("/{session_id}/ws")
async def session_socket(websocket: WebSocket, session_id: str) -> None:
    await websocket.accept()
    try:
        await service.get_progress(session_id)
    except KeyError:
        await websocket.send_json({
            "type": "session.error",
            "session_id": session_id,
            "payload": {"detail": "Session not found"},
        })
        await websocket.close(code=4404)
        return

    send_lock = asyncio.Lock()
    active_task: asyncio.Task[None] | None = None

    async def send_json(payload: dict) -> None:
        async with send_lock:
            await websocket.send_json(payload)

    async def cancel_active_task() -> None:
        nonlocal active_task
        if active_task is not None and not active_task.done():
            active_task.cancel()
            with suppress(asyncio.CancelledError):
                await active_task
        active_task = None

    async def run_generation(generation_id: str, event: ClientEvent) -> None:
        try:
            reply = await service.generate_reply(session_id, event, generation_id=generation_id)
            if reply is not None and await service.is_generation_active(session_id, generation_id):
                await send_json(reply)
        except asyncio.CancelledError:
            return
        except KeyError:
            await send_json({
                "type": "session.error",
                "session_id": session_id,
                "payload": {"detail": "Session not found"},
            })
        except WebSocketDisconnect:
            return
        except Exception as exc:
            logger.exception("Generation %s failed in session %s", generation_id, session_id)
            if await service.is_generation_active(session_id, generation_id):
                await send_json({
                    "type": "session.error",
                    "session_id": session_id,
                    "generation_id": generation_id,
                    "payload": {"detail": f"Не удалось сформировать ответ: {exc}"},
                })

    await send_json({"type": "session.state", "session_id": session_id, "payload": {"status": "connected"}})
    generation_id = await service.begin_generation(session_id)
    await send_json({
        "type": "session.state",
        "session_id": session_id,
        "generation_id": generation_id,
        "payload": {"status": "thinking"},
    })
    active_task = asyncio.create_task(run_generation(
        generation_id,
        ClientEvent(type="lesson.start", session_id=session_id, payload={}),
    ))

    try:
        while True:
            raw = await websocket.receive_json()
            event = ClientEvent.model_validate(raw)
            if event.type in {"user.text", "user.audio.finish"}:
                await cancel_active_task()
                generation_id = await service.begin_generation(session_id)
                await send_json({
                    "type": "session.state",
                    "session_id": session_id,
                    "generation_id": generation_id,
                    "payload": {"status": "thinking"},
                })
                active_task = asyncio.create_task(run_generation(generation_id, event))
            elif event.type == "session.interrupt":
                await cancel_active_task()
                interrupted = await service.interrupt(session_id, event.generation_id)
                await send_json(interrupted)
            else:
                for outgoing in await service.handle_event(session_id, event):
                    await send_json(outgoing)
    except KeyError:
        await cancel_active_task()
        await send_json({
            "type": "session.error",
            "session_id": session_id,
            "payload": {"detail": "Session not found"},
        })
        await websocket.close(code=4404)
    except WebSocketDisconnect:
        await cancel_active_task()
        await service.disconnect(session_id)
