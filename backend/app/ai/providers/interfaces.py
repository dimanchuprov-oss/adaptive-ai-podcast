from dataclasses import dataclass
from typing import Protocol

@dataclass
class LLMTurn:
    speaker_id: str
    text: str
    citations: list[dict]
    emotion: str = "neutral"
    tokens_used: int = 0
    provider: str = "stub"


class LLMProvider(Protocol):
    async def generate(
        self,
        prompt: str,
        context: list[dict],
        speaker_id: str,
        history: list[dict[str, str]] | None = None,
        presenter_prompt: str = "",
        course_title: str = "",
    ) -> LLMTurn: ...


class STTProvider(Protocol):
    async def transcribe(self, audio: bytes, content_type: str = "audio/ogg") -> str: ...


class TTSProvider(Protocol):
    async def synthesize(self, text: str, voice_id: str) -> bytes: ...
