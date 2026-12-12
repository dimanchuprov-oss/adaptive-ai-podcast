from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from app.sessions.service import SessionService
from app.realtime.protocol import ClientEvent

router = APIRouter()
service = SessionService()

class StartSessionRequest(BaseModel):
    course_id: str

@router.post("")
async def start_session(request: StartSessionRequest) -> dict:
    try:
        return await service.start(course_id=request.course_id, user_id="demo-user")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

@router.websocket("/{session_id}/ws")
async def session_socket(websocket: WebSocket, session_id: str) -> None:
    await websocket.accept()
    await websocket.send_json({"type": "session.state", "session_id": session_id, "payload": {"status": "connected"}})
    try:
        while True:
            raw = await websocket.receive_json()
            event = ClientEvent.model_validate(raw)
            for outgoing in await service.handle_event(session_id, event):
                await websocket.send_json(outgoing)
    except WebSocketDisconnect:
        await service.disconnect(session_id)
