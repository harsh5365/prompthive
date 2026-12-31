from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class AuditEntry:
    occurred_at: datetime
    correlation_id: UUID
    actor_id: UUID | None
    action: str
    target_id: UUID | None
    status: int
    duration_ms: int | None
    error_code: str | None
    job_id: UUID | None
    job_status: str | None
    failure_reason: str | None = None
    severity: str = "info"
    responsible: str | None = None
    next_step: str | None = None
    retryable: bool | None = None
