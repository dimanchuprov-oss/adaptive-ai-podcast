from app.ai.providers.stub import StubSTTProvider, StubTTSProvider
from app.ai.providers.yandex import YandexSpeechKitSTTProvider, YandexSpeechKitTTSProvider
from app.core.config import settings


class VoiceService:
    def __init__(self) -> None:
        if settings.stt_provider == "yandex":
            self.stt = YandexSpeechKitSTTProvider(
                settings.yandex_api_key,
                settings.yandex_cloud_folder_id,
                settings.yandex_speechkit_endpoint,
            )
        else:
            self.stt = StubSTTProvider()

        if settings.tts_provider == "yandex":
            self.tts = YandexSpeechKitTTSProvider(
                settings.yandex_api_key,
                settings.yandex_cloud_folder_id,
            )
        else:
            self.tts = StubTTSProvider()

    async def transcribe(self, audio: bytes) -> str:
        return await self.stt.transcribe(audio)

    async def synthesize(self, text: str, voice_id: str) -> bytes:
        return await self.tts.synthesize(text, voice_id)
