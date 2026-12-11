"""Yandex Cloud provider boundaries.

The first implementation keeps network calls behind these classes. This lets the
MVP run in stub mode locally and switch to Yandex credentials in deployment.
"""
from app.ai.providers.interfaces import LLMTurn

class YandexSpeechKitSTTProvider:
    def __init__(self, api_key: str, endpoint: str) -> None:
        self.api_key = api_key
        self.endpoint = endpoint

    async def transcribe(self, audio: bytes) -> str:
        # TODO: send audio to SpeechKit STT v3 and normalize the response.
        # Keep audio format/sample rate handling in voice/service.py.
        raise NotImplementedError("Yandex SpeechKit STT adapter is not wired yet")

class YandexGPTProvider:
    def __init__(self, api_key: str, model_uri: str) -> None:
        self.api_key = api_key
        self.model_uri = model_uri

    async def generate(self, prompt: str, context: list[dict], speaker_id: str) -> LLMTurn:
        # TODO: call Yandex AI Studio with structured JSON output.
        raise NotImplementedError("YandexGPT adapter is not wired yet")
