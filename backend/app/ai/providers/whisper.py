"""Optional Whisper STT boundary.

Whisper can be self-hosted or replaced by an external endpoint. The domain
layer only depends on the STTProvider protocol.
"""

class WhisperSTTProvider:
    def __init__(self, model_name: str = "small") -> None:
        self.model_name = model_name

    async def transcribe(self, audio: bytes) -> str:
        # TODO: connect faster-whisper or a managed Whisper endpoint.
        raise NotImplementedError("Whisper adapter is not wired yet")
