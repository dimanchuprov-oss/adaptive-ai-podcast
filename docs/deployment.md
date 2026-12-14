# Деплой MVP до защиты

## Решение для MVP

Деплой приложения выполняется на одном недорогом VPS, а Yandex Cloud используется только как AI-провайдер.

### На VPS

- Backend FastAPI;
- Frontend Next.js;
- background worker;
- PostgreSQL с расширением `vector` через образ `pgvector/pgvector:pg16`;
- Redis;
- локальная папка `backend/storage` для исходных PDF, DOCX и аудио; метаданные и RAG-чанки хранятся в базе данных;
- Nginx и HTTPS — только если нужен внешний публичный адрес.

Эти сервисы уже описаны в корневом `docker-compose.yml`.

### В Yandex Cloud

Оставляем только:

- SpeechKit STT — распознавание русского голоса;
- SpeechKit TTS — озвучка ведущих;
- YandexGPT — генерация реплик, если не выбран другой LLM.

Не создаём для MVP в Yandex Cloud отдельные VM, Managed PostgreSQL, Managed Valkey и Object Storage.

## Что должен сделать друг в Yandex Cloud

1. Выбрать или создать один Folder для проекта.
2. Создать отдельный Service Account, например `interactive-podcast-ai`.
3. Назначить ему роли:
   - `ai.speechkit-stt.user`;
   - `ai.speechkit-tts.user`;
   - `ai.languageModels.user` — только если используем YandexGPT.
4. Создать API key для этого service account.
5. Проверить, что API key действительно работает для выбранного Folder.

В чат и в git ключ не отправлять. Друг передаёт API key только тебе по защищённому каналу или вводит его сразу в `.env` на VPS.

## Что друг должен прислать тебе

Достаточно двух значений:

```env
YANDEX_CLOUD_FOLDER_ID=folder_id_из_консоли
YANDEX_API_KEY=секретный_api_key
```

Дополнительно можно прислать:

```text
SERVICE_ACCOUNT_ID=идентификатор сервисного аккаунта
```

`SERVICE_ACCOUNT_ID` нужен только для аудита и управления ключом; приложение для MVP может работать без него.

## Что не нужно просить у друга

- VM в Yandex Cloud;
- Managed PostgreSQL;
- Managed Valkey/Redis;
- Object Storage;
- VPC и отдельные security groups;
- домен и сертификат.

## Локальные настройки приложения

```env
STORAGE_BACKEND=local
LOCAL_STORAGE_DIR=storage
LLM_PROVIDER=yandex
STT_PROVIDER=yandex
TTS_PROVIDER=yandex
YANDEX_CLOUD_FOLDER_ID=...
YANDEX_API_KEY=...
YANDEX_SPEECHKIT_ENDPOINT=https://stt.api.cloud.yandex.net
YANDEX_GPT_MODEL_URI=gpt://<folder_id>/<model>/latest
DATABASE_URL=postgresql+asyncpg://app:app@postgres:5432/podcast
REDIS_URL=redis://redis:6379/0
MAX_UPLOAD_SIZE_BYTES=20971520
```

После загрузки backend сразу сохраняет оригинал в `backend/storage`, извлекает текст из PDF/DOCX/TXT/MD и автоматически индексирует его фрагментами в базе данных. S3-совместимое хранилище можно включить отдельно, задав `STORAGE_BACKEND=s3` и параметры `S3_*`.

Для внешнего S3-совместимого хранилища (в том числе Yandex Object Storage) укажи уникальный bucket и статический ключ доступа в `S3_*` (для Yandex Object Storage: `S3_ENDPOINT=https://storage.yandexcloud.net`, `S3_REGION=ru-central1`, `S3_ADDRESSING_STYLE=path`). Локальный MinIO в `docker-compose.yml` вынесен в профиль `local-s3` (`docker compose --profile local-s3 up`).

Локальные файлы, загруженные до перехода на S3, можно перенести командой из `backend` (для локальной SQLite-базы), предварительно выбрав `STORAGE_BACKEND=s3`:

```bash
cd backend
DATABASE_URL=sqlite+aiosqlite:///./local.db \
S3_ENDPOINT=http://127.0.0.1:9000 \
python -m app.storage.migrate_local
```

Команда обновляет `documents.storage_path`, но намеренно оставляет локальные оригиналы для проверки и ручной очистки. До получения AI-ключей разработка идёт с `stub`-провайдерами. Настоящие секреты не коммитятся.
