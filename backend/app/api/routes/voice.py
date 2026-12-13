from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from app.voice.service import VoiceService

router = APIRouter()
service = VoiceService()


@router.post("/transcribe")
async def transcribe(audio: UploadFile = File(...)) -> dict:
    content = await audio.read()
    if not content:
        raise HTTPException(status_code=400, detail="Audio payload is empty")
    try:
        text = await service.transcribe(content, content_type=audio.content_type or "audio/ogg")
    except Exception as exc:
        raise HTTPException(status_code=503, detail="STT provider unavailable") from exc
    return {"text": text}


@router.post("/synthesize")
async def synthesize(text: str = Form(...), voice_id: str = Form("alena")) -> Response:
    try:
        audio = await service.synthesize(text, voice_id)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="TTS provider unavailable") from exc
    if audio[:4] == b"FORM":
        media_type = "audio/aiff"
    elif audio[:4] == b"OggS":
        media_type = "audio/ogg"
    else:
        media_type = "audio/mpeg"
    return Response(content=audio, media_type=media_type)
