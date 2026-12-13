# Архитектура MVP

Система реализована как модульный монолит на FastAPI + PostgreSQL с веб-клиентом на Next.js 15 и следует гибридной схеме из целевой технической архитектуры v1.0 («VPS + Docker Compose + Yandex AI API»):
- REST-запросы (`/api/*`, включая `/api/voice/transcribe` и `/api/voice/synthesize`) идут из браузера через rewrite proxy в `next.config.mjs` (`BACKEND_URL`), а WebSocket подключается напрямую к backend (`/api/sessions/{id}/ws`).
- `SessionService` управляет состоянием учебной сессии, очередью реплик, планом урока и активным `generation_id`.
- `RAGService` извлекает фрагменты строго по материалам курса (русский стемминг, порог отсечения нерелевантных совпадений и `last_context` для коротких уточнений до 4 токенов).
- `Orchestrator` чередует двух ведущих (`alexander` и `ekaterina`), учитывает бюджет через `UsageGuard` и проверяет отказ модели (`_is_refusal`).
- Адаптеры изолируют интеграции с YandexGPT, SpeechKit (STT/TTS) и S3 (`S3ObjectStorage`: Yandex Object Storage по умолчанию или локальный MinIO через `--profile local-s3`).

## Поток вопроса и перебивания

1. При голосовом вопросе `micRecorder.ts` записывает `16 kHz mono LPCM` (автостоп через 25 с), отправляет аудио на `POST /api/voice/transcribe` (`YandexSpeechKitSTTProvider`) и получает текст; при текстовом вопросе текст передаётся сразу.
2. Клиент отправляет `user.text` или `user.audio.finish` по WebSocket.
3. Обработчик `/api/sessions/{id}/ws` отменяет активную `asyncio.Task` генерации и регистрирует новый `generation_id`.
4. `RAGService` ищет чанки по `course_id`. Если ничего не найдено и уточнение не опирается на `last_context`, `Orchestrator` возвращает ответ `rag_guard` без вызова LLM и с пустыми цитатами.
5. `Orchestrator` через `YandexGPTProvider` (или `StubLLMProvider` при ошибке / исчерпании бюджета `UsageGuard`) формирует ответ ведущего; при срабатывании `_is_refusal` цитаты принудительно очищаются.
6. Фронтенд озвучивает текст через `POST /api/voice/synthesize` (`YandexSpeechKitTTSProvider`, MP3) и синхронизирует позы ведущих в `AvatarStage` (`.webp`-спрайты).
7. При нажатии «Перебить» (`session.interrupt`) сервер отменяет `asyncio.Task`, а клиент обрывает `<audio>`, отменяет HTTP-синтез и игнорирует события с отменённым `generation_id`.
8. `LearningPlanEngine` и `AssessmentService` обслуживают `/progress`, `/quiz`, `/quiz/answers` и при неверном ответе вставляют блок «Дополнительное объяснение».

## Границы модулей и оговорки MVP

- `courses`: создание курсов, загрузка файлов и синхронная индексация `MaterialIngestion` (`.pdf`, `.docx`, `.txt`, `.md`).
- `storage`: адаптер `S3ObjectStorage` для Yandex Object Storage и профиля `--profile local-s3` (MinIO).
- `sessions`: состояние учебной сессии, история реплик, перебивания и отмена задач (детальные реплики и блоки плана в памяти сессии; в БД сохраняются `status`, `active_generation_id`, `plan_version`, `turn_count`).
- `ai`: `Orchestrator`, `RAGService`, ролевые промпты (`alexander.md`, `moderator.md`) и адаптеры провайдеров.
- `learning` / `assessments`: `LearningPlanEngine` и `AssessmentService`.
- `voice` / `realtime`: SpeechKit STT/TTS провайдеры (`VoiceService`) и модели WebSocket-событий (`ClientEvent`).
- `avatars`: метаданные двух ведущих (`AVATARS`) и фронтенд-рендерер `AvatarStage`.
- `monitoring`: `UsageGuard` и учёт расхода токенов (`totalTokens`).
- **Запланировано после MVP (целевой контур v1.0):** `Caddy/Nginx` на VPS перед приложением, отдельный `worker`-контейнер с очередью на `Redis`, векторные эмбеддинги `pgvector`, авторизация `AuthService` (JWT/RBAC) и вынос истории сессии в отдельные таблицы БД.
