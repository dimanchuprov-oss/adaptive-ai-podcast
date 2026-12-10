# Database schema

Минимальные сущности: `users`, `courses`, `course_documents`, `document_chunks`, `sessions`, `session_events`, `learning_plan_versions`, `assessment_attempts`, `usage_records`.

Каждая сессия принадлежит пользователю и курсу; каждый chunk принадлежит документу и курсу; все запросы фильтруются правами доступа.
