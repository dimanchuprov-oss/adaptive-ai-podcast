import logging

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from app.voice.service import VoiceService

logger = logging.getLogger(__name__)
router = APIRouter()
service = VoiceService()


@router.post("/transcribe")
async def transcribe(audio: UploadFile = File(...)) -> dict:
    content = await audio.read()
    if not content:
        raise HTTPException(status_code=400, detail="Audio payload is empty")
    try:
        text = await service.transcribe(content, content_type=audio.content_type or "audio/ogg")
    except ValueError as exc:
        logger.warning("Invalid STT request (%s): %s", audio.content_type, exc)
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("STT provider failure (content_type=%s, bytes=%d)", audio.content_type, len(content))
        raise HTTPException(status_code=503, detail="STT provider unavailable") from exc
    if service.stt_provider_name == "stub":
        logger.warning("Returning stub STT transcription; configure STT_PROVIDER=yandex for real SpeechKit")
    return {"text": text, "provider": service.stt_provider_name}


@router.post("/synthesize")
async def synthesize(text: str = Form(...), voice_id: str = Form("alena")) -> Response:
    try:
        audio = await service.synthesize(text, voice_id)
    except Exception as exc:
        logger.exception("TTS provider failure (voice_id=%s, chars=%d)", voice_id, len(text))
        raise HTTPException(status_code=503, detail="TTS provider unavailable") from exc
    if audio[:4] == b"FORM":
        media_type = "audio/aiff"
    elif audio[:4] == b"OggS":
        media_type = "audio/ogg"
    else:
        media_type = "audio/mpeg"
    return Response(content=audio, media_type=media_type)
