from app.ai.providers.interfaces import LLMTurn

class StubLLMProvider:
    async def generate(self, prompt: str, context: list[dict], speaker_id: str) -> LLMTurn:
        citations = [{"source_id": item["source_id"], "locator": item["locator"]} for item in context]
        if not context:
            text = "По загруженным материалам нет подтверждённого ответа на этот вопрос. Уточните формулировку или загрузите релевантный документ."
        else:
            snippets = [item["text"].strip() for item in context[:2] if item.get("text")]
            summary = " ".join(snippets)
            if len(summary) > 900:
                summary = summary[:900].rsplit(" ", 1)[0] + "…"
            text = f"Разберём это по материалам лекции. {summary}"
        return LLMTurn(speaker_id=speaker_id, text=text, citations=citations)

class StubSTTProvider:
    async def transcribe(self, audio: bytes) -> str:
        return "Тестовый распознанный вопрос"

class StubTTSProvider:
    async def synthesize(self, text: str, voice_id: str) -> bytes:
        return b""
