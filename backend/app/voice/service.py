import logging

from app.ai.providers.interfaces import STTProvider, TTSProvider
from app.ai.providers.stub import StubSTTProvider, StubTTSProvider
from app.ai.providers.yandex import YandexSpeechKitSTTProvider, YandexSpeechKitTTSProvider
from app.core.config import settings

logger = logging.getLogger(__name__)


def _has_yandex_credentials() -> bool:
    return bool(
        settings.yandex_cloud_folder_id
        and (settings.yandex_api_key or settings.yandex_iam_token)
    )


class VoiceService:
    def __init__(self) -> None:
        self.stt: STTProvider
        self.tts: TTSProvider
        self.stt_provider_name: str
        self.tts_provider_name: str

        yandex_ready = settings.llm_provider == "yandex" and _has_yandex_credentials()

        if settings.stt_provider == "yandex" or (settings.stt_provider == "stub" and yandex_ready):
            if settings.stt_provider != "yandex":
                logger.warning(
                    "STT_PROVIDER=%s while LLM_PROVIDER=yandex with Yandex credentials — auto-enabling YandexSpeechKitSTTProvider",
                    settings.stt_provider,
                )
            self.stt = YandexSpeechKitSTTProvider(
                settings.yandex_api_key,
                settings.yandex_cloud_folder_id,
                settings.yandex_speechkit_endpoint,
                settings.yandex_iam_token,
            )
            self.stt_provider_name = "yandex"
        else:
            logger.warning(
                "VoiceService using StubSTTProvider (stt_provider=%s, llm_provider=%s)",
                settings.stt_provider,
                settings.llm_provider,
            )
            self.stt = StubSTTProvider()
            self.stt_provider_name = "stub"

        if settings.tts_provider == "yandex" or (settings.tts_provider == "stub" and yandex_ready):
            if settings.tts_provider != "yandex":
                logger.warning(
                    "TTS_PROVIDER=%s while LLM_PROVIDER=yandex with Yandex credentials — auto-enabling YandexSpeechKitTTSProvider",
                    settings.tts_provider,
                )
            self.tts = YandexSpeechKitTTSProvider(
                settings.yandex_api_key,
                settings.yandex_cloud_folder_id,
                settings.yandex_iam_token,
            )
            self.tts_provider_name = "yandex"
        else:
            self.tts = StubTTSProvider()
            self.tts_provider_name = "stub"

    async def transcribe(self, audio: bytes, content_type: str = "audio/ogg") -> str:
        return await self.stt.transcribe(audio, content_type=content_type)

    async def synthesize(self, text: str, voice_id: str) -> bytes:
        return await self.tts.synthesize(text, voice_id)
