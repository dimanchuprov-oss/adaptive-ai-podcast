from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from app.voice.service import VoiceService

router = APIRouter()
service = VoiceService()


@router.post("/transcribe")
async def transcribe(audio: UploadFile = File(...)) -> dict:
    text = await service.transcribe(await audio.read())
    return {"text": text}


@router.post("/synthesize")
async def synthesize(text: str = Form(...), voice_id: str = Form("alena")) -> Response:
    try:
        audio = await service.synthesize(text, voice_id)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="TTS provider unavailable") from exc
    media_type = "audio/aiff" if audio[:4] == b"FORM" else "audio/ogg"
    return Response(content=audio, media_type=media_type)
