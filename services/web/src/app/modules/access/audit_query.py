from dataclasses import dataclass
from datetime import date
from typing import Literal
from uuid import UUID


@dataclass(frozen=True, slots=True)
class AuditQuery:
    limit: int
    offset: int
    snapshot: int | None
    actor_id: UUID | None
    correlation_id: UUID | None
    show: Literal["all", "issues", "success", "changes", "attention"]
    search: str
    matching_users: list[UUID]
    matching_actions: list[str]
    start: date | None
    end: date | None
    summary: bool
