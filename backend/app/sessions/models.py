from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.core.config import settings
from app.learning.plan import LearningPlan
from app.monitoring.usage import UsageGuard


@dataclass
class LearningSession:
    id: str
    course_id: str
    user_id: str
    status: str = "created"
    course_title: str = ""
    active_generation_id: str | None = None
    plan_version: int = 1
    plan: LearningPlan | None = None
    turn_count: int = 0
    history: list[dict[str, str]] = field(default_factory=list)
    last_context: list[dict] = field(default_factory=list)
    quiz_attempts: list[dict] = field(default_factory=list)
    cancelled_generation_ids: set[str] = field(default_factory=set)
    usage_guard: UsageGuard = field(default_factory=lambda: UsageGuard(settings.ai_session_budget))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
