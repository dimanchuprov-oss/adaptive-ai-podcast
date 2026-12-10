from dataclasses import dataclass
from typing import Protocol

@dataclass
class LLMTurn:
    speaker_id: str
    text: str
    citations: list[dict]

class LLMProvider(Protocol):
    async def generate(self, prompt: str, context: list[dict], speaker_id: str) -> LLMTurn: ...

class STTProvider(Protocol):
    async def transcribe(self, audio: bytes) -> str: ...

class TTSProvider(Protocol):
    async def synthesize(self, text: str, voice_id: str) -> bytes: ...
