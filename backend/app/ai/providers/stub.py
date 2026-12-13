from app.ai.providers.interfaces import LLMTurn


class StubLLMProvider:
    async def generate(
        self,
        prompt: str,
        context: list[dict],
        speaker_id: str,
        history: list[dict[str, str]] | None = None,
        presenter_prompt: str = "",
        course_title: str = "",
    ) -> LLMTurn:
        del prompt, history, presenter_prompt, course_title
        citations = [
            {
                "source_id": item["source_id"],
                "locator": item["locator"],
                **({"filename": item["filename"]} if item.get("filename") else {}),
            }
            for item in context
        ]
        if not context:
            text = "По загруженным материалам нет подтверждённого ответа на этот вопрос. Уточните формулировку или загрузите релевантный документ."
            emotion = "serious"
        else:
            excerpt = next(
                (item["text"].strip() for item in context if item.get("text")),
                "",
            )
            text = f"В материалах сказано: {excerpt}" if excerpt else (
                "В найденном фрагменте нет текста для ответа."
            )
            emotion = "explaining" if speaker_id == "alexander" else "speaking"
        return LLMTurn(
            speaker_id=speaker_id,
            text=text,
            citations=citations,
            emotion=emotion,
            tokens_used=0,
            provider="stub",
        )

class StubSTTProvider:
    async def transcribe(self, audio: bytes, content_type: str = "audio/ogg") -> str:
        del audio, content_type
        return "Расскажи про ключевую идею материала курса"

class StubTTSProvider:
    async def synthesize(self, text: str, voice_id: str) -> bytes:
        return b""
