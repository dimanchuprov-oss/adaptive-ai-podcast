# Архитектура MVP

Система построена как модульный монолит на FastAPI + PostgreSQL + Redis с веб-клиентом на Next.js:
- REST/WebSocket принимаются backend-приложением FastAPI (`sessions`, `courses`, `realtime`).
- `SessionService` управляет состоянием учебной сессии, очередью реплик и версионированием генерации (`generation_id`).
- `RAGService` извлекает и ранжирует фрагменты строго по материалам курса (c Russian stemming, порогом релевантности и `last_context` для уточняющих вопросов).
- `Orchestrator` формирует структурированные реплики двух ведущих (`alexander` и `moderator` / Екатерина), применяет `UsageGuard` и защиту от галлюцинаций (`_is_refusal`).
- Адаптеры провайдеров изолируют интеграции с YandexGPT, Yandex SpeechKit (STT/TTS) и S3-совместимым хранилищем (Yandex Object Storage или локальный MinIO).

## Поток вопроса и перебивания

1. Клиент отправляет `user.text` или `user.audio` (16 kHz LPCM / OggOpus) по WebSocket.
2. `SessionService` проверяет доступ, регистрирует новый `generation_id` и при перебивании отменяет предыдущую асинхронную задачу генерации.
3. При необходимости `YandexSpeechKitSTTProvider` транскрибирует голос слушателя.
4. `RAGService` ищет релевантные чанки только в проиндексированных материалах курса; при отсутствии совпадений контекст не подменяется выдумкой.
5. `Orchestrator` через `YandexGPTProvider` (или `StubLLMProvider` в офлайн-режиме) формирует ответ ведущего с цитатами и проверяет честность отказа.
6. `LearningPlanEngine` и `AssessmentService` обновляют прогресс плана занятия и при необходимости генерируют мини-проверку понимания (`/progress`, `/quiz`, `/quiz/answers`).
7. `YandexSpeechKitTTSProvider` синтезирует аудио, а `AvatarEngine` и фронтенд `AvatarStage` синхронизируют позы ведущих (`.webp`-спрайты).
8. Клиент игнорирует любые входящие WebSocket-события со старым `generation_id`.

## Границы модулей

- `courses`: создание и публикация курсов, загрузка и индексация материалов (PDF/текст/таблицы).
- `storage`: адаптер S3 (`S3ObjectStorage`) для Yandex Object Storage и опционального локального MinIO (`--profile local-s3`).
- `sessions`: жизненный цикл учебной сессии, история реплик, перебивания и отмена задач.
- `ai`: `Orchestrator`, `RAGService`, промпты ролей (`alexander.md`, `moderator.md`) и адаптеры LLM.
- `learning` / `assessments`: `LearningPlanEngine` (адаптация тем) и `AssessmentService` (мини-квизы).
- `voice` / `realtime`: SpeechKit STT/TTS провайдеры и WebSocket-протокол событий.
- `avatars`: управление состояниями двух ведущих (`alexander` и `ekaterina`).
- `monitoring`: `UsageGuard`, учёт квот, задержек и диагностика.
