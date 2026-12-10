from app.ai.providers.stub import StubSTTProvider, StubTTSProvider

class VoiceService:
    def __init__(self) -> None:
        self.stt = StubSTTProvider()
        self.tts = StubTTSProvider()

    async def transcribe(self, audio: bytes) -> str:
        return await self.stt.transcribe(audio)

    async def synthesize(self, text: str, voice_id: str) -> bytes:
        return await self.tts.synthesize(text, voice_id)
