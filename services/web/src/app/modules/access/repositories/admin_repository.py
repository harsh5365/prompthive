from decimal import Decimal
from typing import Protocol
from uuid import UUID

from app.modules.access.activity import Activity
from app.modules.access.audit_entry import AuditEntry
from app.modules.access.audit_query import AuditQuery
from app.modules.access.timeline_event import TimelineEvent
from app.modules.access.audit_record import AuditRecord


class AdminRepository(Protocol):
    def record_request(self, record: AuditRecord) -> None: ...

    def timeline(self, trace: UUID) -> list[TimelineEvent]: ...

    def audit_logs(self, query: AuditQuery) -> tuple[list[AuditEntry], int, dict[str, int]]: ...

    def logs(self, limit: int) -> list[Activity]: ...

    def analytics(self) -> dict[str, int]: ...

    def models(self) -> dict[str, bool]: ...

    def set_model(self, model: str, enabled: bool) -> None: ...

    def grant(
        self, key: UUID, admin: UUID, account: UUID, amount: int
    ) -> Decimal | None: ...
