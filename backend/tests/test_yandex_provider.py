import asyncio
import shutil

import httpx
import pytest

from app.ai.providers.yandex import YandexGPTProvider, YandexSpeechKitTTSProvider


class FakeResponse:
    def __init__(self, json_data: dict | None = None, content: bytes = b"", status_code: int = 200) -> None:
        self._json = json_data or {}
        self.content = content
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            request = httpx.Request("POST", "https://example.test")
            response = httpx.Response(self.status_code, request=request)
            raise httpx.HTTPStatusError("HTTP error", request=request, response=response)

    def json(self) -> dict:
        return self._json


def test_yandex_gpt_formats_context_history_and_parses_usage(monkeypatch):
    captured: dict = {}

    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            del args, kwargs

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            del args

        async def post(self, url: str, headers: dict, json: dict) -> FakeResponse:
            captured["url"] = url
            captured["headers"] = headers
            captured["json"] = json
            return FakeResponse(json_data={
                "result": {
                    "alternatives": [{"message": {"text": "Граф задаёт высоты и русла."}}],
                    "usage": {"totalTokens": "145"},
                },
            })

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)

    provider = YandexGPTProvider(api_key="test-key", folder_id="folder-123")
    turn = asyncio.run(provider.generate(
        prompt="Как работает граф?",
        context=[
            {
                "source_id": "doc-1",
                "filename": "notes.docx",
                "locator": "документ",
                "text": "Краткая выдержка",
                "context_text": "Полный фрагмент про граф высот.",
            },
            {
                "source_id": "doc-1",
                "filename": "notes.docx",
                "locator": "документ",
                "text": "Краткая выдержка",
                "context_text": "Полный фрагмент про граф высот.",
            },
        ],
        speaker_id="alexander",
        history=[{"role": "user", "text": "Привет"}, {"role": "assistant", "text": "Здравствуйте"}],
        presenter_prompt="# Александр\nРоль: эксперт.",
        course_title="Рельеф",
    ))

    assert captured["headers"]["Authorization"] == "Api-Key test-key"
    assert captured["headers"]["x-folder-id"] == "folder-123"
    assert captured["json"]["modelUri"] == "gpt://folder-123/yandexgpt/latest"
    system_prompt = captured["json"]["messages"][0]["text"]
    assert "[Источник 1 | notes.docx | документ]" in system_prompt
    assert "Полный фрагмент про граф высот." in system_prompt
    assert "{'source_id'" not in system_prompt
    assert len(captured["json"]["messages"]) == 4
    assert turn.text == "Граф задаёт высоты и русла."
    assert turn.tokens_used == 145
    assert turn.provider == "yandex"
    assert len(turn.citations) == 1
    assert turn.citations[0]["filename"] == "notes.docx"


def test_yandex_tts_requests_mp3_and_handles_missing_say_in_linux(monkeypatch):
    captured: dict = {}

    class FailingClient:
        def __init__(self, *args, **kwargs) -> None:
            del args, kwargs

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            del args

        async def post(self, url: str, headers: dict, data: dict) -> FakeResponse:
            captured["url"] = url
            captured["headers"] = headers
            captured["data"] = data
            return FakeResponse(status_code=403)

    monkeypatch.setattr(httpx, "AsyncClient", FailingClient)
    monkeypatch.setattr(shutil, "which", lambda name: None)

    provider = YandexSpeechKitTTSProvider(api_key="test-key", folder_id="folder-123")
    with pytest.raises(RuntimeError, match="Yandex TTS недоступен"):
        asyncio.run(provider.synthesize("Привет, слушатель!", "filipp"))

    assert captured["data"]["format"] == "mp3"
    assert captured["data"]["voice"] == "filipp"


def test_yandex_gpt_clears_citations_when_reply_is_refusal(monkeypatch):
    class RefusalClient:
        def __init__(self, *args, **kwargs) -> None:
            del args, kwargs

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            del args

        async def post(self, url: str, headers: dict, json: dict) -> FakeResponse:
            del url, headers, json
            return FakeResponse(json_data={
                "result": {
                    "alternatives": [{
                        "message": {"text": "В приведенных фрагментах недостаточно данных для ответа на этот вопрос."},
                    }],
                    "usage": {"totalTokens": "30"},
                },
            })

    monkeypatch.setattr(httpx, "AsyncClient", RefusalClient)
    provider = YandexGPTProvider(api_key="test-key", folder_id="folder-123")
    turn = asyncio.run(provider.generate(
        prompt="Какой смартфон лучше?",
        context=[{"source_id": "doc-1", "locator": "страница 1", "text": "Модель рельефа"}],
        speaker_id="alexander",
    ))

    assert turn.citations == []
    assert turn.emotion == "serious"


def test_yandex_stt_sends_lpcm_16k_and_oggopus_and_rejects_webm(monkeypatch):
    from app.ai.providers.yandex import YandexSpeechKitSTTProvider

    captured_calls: list[dict] = []

    class FakeSTTClient:
        def __init__(self, *args, **kwargs) -> None:
            del args, kwargs

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            del args

        async def post(self, url: str, params: dict, headers: dict, content: bytes) -> FakeResponse:
            captured_calls.append({"url": url, "params": params, "headers": headers, "content": content})
            return FakeResponse(json_data={"result": "Что такое трёхцветный граф?"})

    monkeypatch.setattr(httpx, "AsyncClient", FakeSTTClient)
    provider = YandexSpeechKitSTTProvider(
        api_key="test-key",
        folder_id="folder-123",
        endpoint="https://stt.api.cloud.yandex.net",
    )

    lpcm_text = asyncio.run(provider.transcribe(b"\x01\x02\x03\x04", content_type="audio/lpcm"))
    ogg_text = asyncio.run(provider.transcribe(b"OggS\x00", content_type="audio/ogg;codecs=opus"))

    assert lpcm_text == "Что такое трёхцветный граф?"
    assert ogg_text == "Что такое трёхцветный граф?"
    assert captured_calls[0]["params"]["format"] == "lpcm"
    assert captured_calls[0]["params"]["sampleRateHertz"] == "16000"
    assert captured_calls[1]["params"]["format"] == "oggopus"

    with pytest.raises(ValueError, match="Неподдерживаемый формат аудио"):
        asyncio.run(provider.transcribe(b"webm-bytes", content_type="audio/webm;codecs=opus"))


def test_voice_service_auto_enables_yandex_when_llm_is_yandex_with_creds(monkeypatch):
    from app.core.config import settings
    from app.voice.service import VoiceService

    monkeypatch.setattr(settings, "llm_provider", "yandex")
    monkeypatch.setattr(settings, "stt_provider", "stub")
    monkeypatch.setattr(settings, "tts_provider", "stub")
    monkeypatch.setattr(settings, "yandex_cloud_folder_id", "folder-123")
    monkeypatch.setattr(settings, "yandex_api_key", "api-key-123")

    svc = VoiceService()
    assert svc.stt_provider_name == "yandex"
    assert svc.tts_provider_name == "yandex"

    monkeypatch.setattr(settings, "llm_provider", "stub")
    stub_svc = VoiceService()
    assert stub_svc.stt_provider_name == "stub"
    assert stub_svc.tts_provider_name == "stub"
    assert asyncio.run(stub_svc.transcribe(b"abc", content_type="audio/lpcm")) == (
        "Расскажи про ключевую идею материала курса"
    )


def test_voice_transcribe_route_reports_active_provider(monkeypatch):
    from fastapi.testclient import TestClient

    from app.api.routes import voice as voice_route
    from app.core.config import settings
    from app.main import app
    from app.voice.service import VoiceService

    monkeypatch.setattr(settings, "llm_provider", "stub")
    monkeypatch.setattr(settings, "stt_provider", "stub")
    monkeypatch.setattr(settings, "tts_provider", "stub")
    monkeypatch.setattr(voice_route, "service", VoiceService())

    client = TestClient(app)
    resp = client.post(
        "/api/voice/transcribe",
        files={"audio": ("question.pcm", b"\x01\x02\x03\x04", "audio/lpcm")},
    )
    assert resp.status_code == 200
    assert resp.json()["provider"] == "stub"
    assert resp.json()["text"] == "Расскажи про ключевую идею материала курса"

