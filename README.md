# Interactive AI Learning Platform

**Интерактивная платформа корпоративного обучения с AI-ведущими.**

Платформа позволяет проходить учебные материалы в формате интерактивного аудио/видеоподкаста, где два виртуальных ведущих обсуждают тему, отвечают на вопросы пользователя и адаптируют дальнейший ход занятия.

## Основные возможности

- **AI Hosts** — два специализированных виртуальных ведущих с разными ролями.
- **Interactive Learning** — голосовое и текстовое взаимодействие во время занятия.
- **RAG** — ответы на основе проверенных учебных материалов с указанием источников.
- **Real-time Interruption** — возможность перебить ведущего без ожидания завершения текущей генерации.
- **Adaptive Learning** — динамическая перестройка учебного плана.
- **Progress Tracking** — сохранение прогресса и проверка усвоения материала.

## Архитектура

Проект использует гибридную облачную архитектуру с собственным AI Orchestrator и независимыми адаптерами AI-провайдеров.

| Компонент | Технологии |
|---|---|
| Frontend | React, Next.js, TypeScript |
| Backend | Python, FastAPI |
| Database | PostgreSQL, pgvector |
| Cache / Queue | Redis |
| Background Tasks | Celery |
| Storage | Yandex Object Storage / S3 |
| LLM | Yandex AI Studio + Provider Adapters |
| Speech | Yandex SpeechKit |
| Deployment | Docker, Yandex Cloud |

### Архитектурные принципы

- Modular Monolith — модульная структура backend без преждевременного перехода к микросервисам.
- AI Orchestration — централизованное управление интеллектуальными участниками.
- Provider Independence — возможность замены поставщиков моделей и речевых сервисов.
- Event-Driven Interaction — событийное управление диалогом и состояниями сессии.
- Grounded Generation — генерация ответов на основе проверенных источников.

## Структура проекта

```text
interactive-learning-platform/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── modules/
│   │   │   ├── auth/
│   │   │   ├── courses/
│   │   │   ├── knowledge_base/
│   │   │   ├── orchestration/
│   │   │   ├── learning/
│   │   │   ├── sessions/
│   │   │   └── assessment/
│   │   └── main.py
│   └── tests/
├── frontend/
├── infrastructure/
├── docs/
├── .env.example
└── README.md
```

## Запуск проекта

### Требования

- Python 3.12+
- Node.js 20+
- Docker и Docker Compose

### Конфигурация

```bash
cp .env.example .env
```

Заполните необходимые переменные окружения и API-ключи используемых провайдеров.

### Запуск инфраструктуры

```bash
docker compose up -d
```

### Запуск Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Запуск Frontend

```bash
cd frontend
npm install
npm run dev
```

Команды запуска являются целевым сценарием разработки и будут уточняться по мере реализации компонентов.

## Документация

- [Архитектура системы](docs/architecture.md)
- [AI Orchestration](docs/ai-orchestration.md)
- [RAG Pipeline](docs/rag-pipeline.md)
- [Real-time Interaction](docs/realtime-interaction.md)
- [Database Schema](docs/database-schema.md)
- [Roadmap](docs/roadmap.md)

## Статус проекта

Проект находится на стадии проектирования и разработки MVP в рамках семестрового проекта.

## License

TBD
