from dataclasses import dataclass, field
from datetime import datetime, timezone

@dataclass
class LearningSession:
    id: str
    course_id: str
    user_id: str
    status: str = "created"
    active_generation_id: str | None = None
    plan_version: int = 1
    turn_count: int = 0
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
