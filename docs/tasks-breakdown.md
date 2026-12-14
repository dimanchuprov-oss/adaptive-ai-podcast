# План реализации и разбиение задач (WBS) по команде

Документ задаёт разбиение задач по 5 ролям команды с приоритетами (`P0` — базовый сценарий демонстрации, `P1` — усиление MVP к защите, `P2` — развитие после защиты) и актуальным статусом в коде.

---

## 1. Матрица задач по ролям

### Роль 1. Backend / Cloud (инфраструктура, БД, хранение файлов)
| Код | Задача | Приоритет | Зависимости | Статус |
|---|---|---|---|---|
| BE-1 | Каркас FastAPI, конфиг `.env` / `Settings`, CORS, `/health` и `/api/health` | P0 | — | Готово |
| BE-2 | Модели БД (`courses`, `sessions`, `documents`, `chunks`) и автоинициализация схемы | P0 | BE-1 | Готово |
| BE-3 | Адаптер S3 (`S3ObjectStorage`): Yandex Object Storage и профиль `--profile local-s3` для MinIO | P0 | BE-1 | Готово |
| BE-4 | Docker Compose (`postgres`, `redis`, `backend`, multi-stage `frontend` `standalone`, healthchecks) | P0 | BE-1, FE-1 | Готово |
| BE-5 | Развёртывание на VPS с HTTPS (Caddy/Nginx), бэкапы PostgreSQL и мониторинг логов | P1 | BE-4 | К этапу пилота |
| BE-6 | Таблицы `session_events`, `learning_plan_versions`, `assessment_attempts` и миграции Alembic | P2 | BE-2 | Следующий этап |

### Роль 2. AI / RAG (база знаний, поиск, оркестрация и LLM)
| Код | Задача | Приоритет | Зависимости | Статус |
|---|---|---|---|---|
| AI-1 | `MaterialIngestion`: парсинг `.pdf` (`страница N`), `.docx`, `.txt`, `.md` и нарезка до 1200 символов | P0 | BE-2, BE-3 | Готово |
| AI-2 | `RAGService`: поиск по `course_id`, русский стемминг, отсев нерелевантных совпадений, метаданные файла | P0 | AI-1 | Готово |
| AI-3 | `YandexGPTProvider`: авторизация (`Api-Key`/`IAM`), промпты (`alexander.md`, `moderator.md`), защита от prompt injection | P0 | AI-2 | Готово |
| AI-4 | `Orchestrator`: чередование спикеров, `last_context` для коротких уточнений, очистка цитат при `_is_refusal`, fallback на `StubLLMProvider` | P0 | AI-3 | Готово |
| AI-5 | Векторные эмбеддинги в `pgvector` и гибридный поиск (вектор + полнотекстовый) | P2 | AI-2, BE-2 | Следующий этап |

### Роль 3. Realtime / Voice (WebSocket, речь и контроль расхода)
| Код | Задача | Приоритет | Зависимости | Статус |
|---|---|---|---|---|
| RT-1 | WebSocket `/api/sessions/{id}/ws`, проверка существования `session_id`, обработка `pause`/`resume` | P0 | BE-2 | Готово |
| RT-2 | Отмена генерации в `asyncio.Task` по `session.interrupt` и фильтрация устаревших `generation_id` | P0 | RT-1, AI-4 | Готово |
| RT-3 | `YandexSpeechKitTTSProvider` (`mp3`, таймаут 12 с, dev-fallback на `say` в macOS) и `POST /api/voice/synthesize` | P0 | — | Готово |
| RT-4 | `YandexSpeechKitSTTProvider` (`16 kHz LPCM` / `OggOpus`, таймаут 30 с), `POST /api/voice/transcribe` и `micRecorder.ts` (автостоп 25 с) | P1 | RT-3 | Готово |
| RT-5 | Учёт бюджета сессии в `UsageGuard` (`AI_SESSION_BUDGET`, `totalTokens` из YandexGPT) | P1 | AI-4 | Готово |
| RT-6 | Потоковая генерация и синтез речи по предложениям для снижения задержки | P2 | RT-2, RT-3 | Следующий этап |

### Роль 4. Frontend / Avatars (студия, аватары, прокси, источники)
| Код | Задача | Приоритет | Зависимости | Статус |
|---|---|---|---|---|
| FE-1 | Каталог курсов (`HomePage`), поиск, фильтр по категориям и модалка создания курса с загрузкой файла | P0 | BE-2, BE-3 | Готово |
| FE-2 | Прокси `/api/*` в `next.config.mjs` (`BACKEND_URL`) и `sessionApi.ts` (прямой WS, защита `StrictMode`, `readyState`, `session.error`) | P0 | BE-4, RT-1 | Готово |
| FE-3 | `AvatarStage`: 10 поз `.webp` для Александра и Екатерины (`neutral`, `speaking`, `explaining` и др.), предзагрузка, DOM-маркеры `data-*` | P0 | — | Готово |
| FE-4 | `SessionPanel`: подсветка активного спикера, синхронизация аудио и аватара, карточки источников (`citations`) | P0 | FE-3, RT-2, RT-3 | Готово |
| FE-5 | Интерфейс кнопки «Голос» и карточки «Мини-тест» с прогресс-баром в шапке студии | P1 | RT-4, LN-2 | Готово |

### Роль 5. Learning / QA & Product (адаптация, тесты, документация, пилот)
| Код | Задача | Приоритет | Зависимости | Статус |
|---|---|---|---|---|
| LN-1 | `LearningPlanEngine`: блоки `intro → core → summary`, вставка блока «Дополнительное объяснение» при ошибке | P0 | — | Готово |
| LN-2 | `AssessmentService` и REST API сессии (`/progress`, `/quiz`, `/quiz/answers`) с перестройкой плана | P0 | LN-1, RT-1 | Готово |
| LN-3 | Автотесты `pytest` (29 тестов: RAG, YandexGPT/TTS/STT контракты, Orchestrator, S3, REST+WS) + `mypy` | P0 | AI-4, RT-2, LN-2 | Готово |
| LN-4 | Итоговый отчёт ([report.md](report.md), [report.docx](report.docx)), сравнение с аналогами (NotebookLM и др.) и схемы процесса | P0 | — | Готово |
| LN-5 | Демонстрационный курс, ручной прогон с микрофоном, 3 чистых прогона демо и пилот на 20–30 участниках | P1 | BE-5, FE-5 | Перед защитой / пилот |
| LN-6 | Авторизация JWT/RBAC (`AuthService`), публикация/черновики курсов и расширенная аналитика | P2 | BE-6 | Следующий этап |

---

## 2. Критический путь до защиты

```text
[BE-1..4 Инфра/S3] ──► [AI-1..4 RAG + YandexGPT] ──► [RT-1..5 WS/Голос/Interrupt] ──► [FE-1..5 Студия/Аватары]
                                                                                              │
                                                [LN-1..4 План + Тесты + Отчёт] ◄──────────────┘
                                                               │
                                                [BE-5 VPS + LN-5 Репетиция и пилот]
```

**Резервный сценарий на защите:** при сбое сети или исчерпании квот API оркестратор автоматически переключается на `StubLLMProvider`, а текстовое поле ввода дублирует голосовой канал.
