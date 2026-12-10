from app.ai.providers.interfaces import LLMTurn

class StubLLMProvider:
    async def generate(self, prompt: str, context: list[dict], speaker_id: str) -> LLMTurn:
        citations = [{"source_id": item["source_id"], "locator": item["locator"]} for item in context]
        suffix = " Ответ сформирован в режиме заглушки; подключите LLM-провайдер."
        return LLMTurn(speaker_id=speaker_id, text=(prompt or "Начнём занятие.") + suffix, citations=citations)

class StubSTTProvider:
    async def transcribe(self, audio: bytes) -> str:
        return "Тестовый распознанный вопрос"

class StubTTSProvider:
    async def synthesize(self, text: str, voice_id: str) -> bytes:
        return b""
