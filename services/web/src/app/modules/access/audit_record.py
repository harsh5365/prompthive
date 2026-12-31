from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class AuditRecord:
    correlation_id: UUID
    actor_id: UUID | None
    action: str
    target_id: UUID | None
    status: int
    duration_ms: int
    error_code: str | None
    job_id: UUID | None
