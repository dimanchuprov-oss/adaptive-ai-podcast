from datetime import datetime, timezone
from typing import Any
from pydantic import BaseModel, Field

class ClientEvent(BaseModel):
    type: str
    session_id: str | None = None
    generation_id: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    payload: dict[str, Any] = Field(default_factory=dict)
