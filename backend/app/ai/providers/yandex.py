"""Yandex Cloud provider adapters."""

import asyncio
import tempfile
from pathlib import Path

import httpx

from app.ai.providers.interfaces import LLMTurn


class YandexSpeechKitSTTProvider:
    def __init__(self, api_key: str, folder_id: str, endpoint: str) -> None:
        self.api_key = api_key
        self.folder_id = folder_id
        self.endpoint = endpoint.rstrip("/")

    async def transcribe(self, audio: bytes) -> str:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self.endpoint}/speech/v1/stt:recognize",
                params={"folderId": self.folder_id, "lang": "ru-RU", "format": "oggopus"},
                headers={"Authorization": f"Api-Key {self.api_key}"},
                content=audio,
            )
            response.raise_for_status()
            return response.json().get("result", "")


class YandexSpeechKitTTSProvider:
    def __init__(self, api_key: str, folder_id: str) -> None:
        self.api_key = api_key
        self.folder_id = folder_id

    async def synthesize(self, text: str, voice_id: str) -> bytes:
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                response = await client.post(
                "https://tts.api.cloud.yandex.net/speech/v1/tts:synthesize",
                headers={"Authorization": f"Api-Key {self.api_key}"},
                data={
                    "folderId": self.folder_id,
                    "text": text,
                    "lang": "ru-RU",
                    "voice": voice_id or "alena",
                    "format": "oggopus",
                },
            )
                response.raise_for_status()
                return response.content
        except (httpx.TimeoutException, httpx.HTTPError):
            with tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / "speech.aiff"
                rate = 155 if voice_id == "filipp" else 175
                process = await asyncio.create_subprocess_exec(
                    "say",
                    "-v",
                    "Milena",
                    "-r",
                    str(rate),
                    "-o",
                    str(output),
                    text,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                await process.wait()
                if process.returncode == 0 and output.exists():
                    return output.read_bytes()
            raise RuntimeError("Yandex TTS и локальный fallback недоступны")


class YandexGPTProvider:
    def __init__(self, api_key: str, model_uri: str = "", folder_id: str = "") -> None:
        self.api_key = api_key
        self.model_uri = model_uri or (f"gpt://{folder_id}/yandexgpt/latest" if folder_id else "")

    async def generate(self, prompt: str, context: list[dict], speaker_id: str) -> LLMTurn:
        system = (
            "Отвечай на русском языке только по предоставленным коротким выдержкам. "
            "Дай прямой краткий ответ на вопрос: максимум 2 предложения. "
            "Не пересказывай документ целиком и не повторяй выдержку дословно без необходимости. "
            "Если выдержки недостаточно, прямо скажи об этом."
        )
        if context:
            system += " Источники контекста: " + str(context)

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                "https://llm.api.cloud.yandex.net/foundationModels/v1/completion",
                headers={"Authorization": f"Api-Key {self.api_key}"},
                json={
                    "modelUri": self.model_uri,
                    "completionOptions": {"stream": False, "temperature": 0.3, "maxTokens": 250},
                    "messages": [
                        {"role": "system", "text": system},
                        {"role": "user", "text": prompt},
                    ],
                },
            )
            response.raise_for_status()
            data = response.json()

        text = data["result"]["alternatives"][0]["message"]["text"]
        citations = [{"source_id": item["source_id"], "locator": item["locator"]} for item in context]
        return LLMTurn(speaker_id=speaker_id, text=text, citations=citations)
