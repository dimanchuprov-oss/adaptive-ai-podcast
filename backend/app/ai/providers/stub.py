from app.ai.providers.interfaces import LLMTurn


class StubLLMProvider:
    async def generate(self, prompt: str, context: list[dict], speaker_id: str) -> LLMTurn:
        citations = [{"source_id": item["source_id"], "locator": item["locator"]} for item in context]
        if not context:
            text = "По загруженным материалам нет подтверждённого ответа на этот вопрос. Уточните формулировку или загрузите релевантный документ."
        else:
            excerpt = next(
                (item["text"].strip() for item in context if item.get("text")),
                "",
            )
            text = f"В материалах сказано: {excerpt}" if excerpt else (
                "В найденном фрагменте нет текста для ответа."
            )
        return LLMTurn(speaker_id=speaker_id, text=text, citations=citations)

class StubSTTProvider:
    async def transcribe(self, audio: bytes) -> str:
        return "Тестовый распознанный вопрос"

class StubTTSProvider:
    async def synthesize(self, text: str, voice_id: str) -> bytes:
        return b""
