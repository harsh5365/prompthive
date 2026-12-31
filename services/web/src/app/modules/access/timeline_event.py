from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class TimelineEvent:
    occurred_at: datetime
    action: str
    status: int | None
    actor_id: UUID | None
