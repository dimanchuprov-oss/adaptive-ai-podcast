from dataclasses import dataclass, field
from datetime import datetime, timezone

@dataclass
class Course:
    id: str
    title: str
    description: str = ""
    status: str = "draft"
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
