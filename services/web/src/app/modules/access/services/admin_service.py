from decimal import Decimal
from uuid import UUID

from app.modules.access.activity import Activity
from app.modules.access.audit_entry import AuditEntry
from app.modules.access.audit_query import AuditQuery
from app.modules.access.timeline_event import TimelineEvent
from app.modules.access.audit_record import AuditRecord
from app.modules.access.outcomes import explain
from app.modules.access.directory_page import DirectoryPage
from app.modules.access.repositories.admin_repository import AdminRepository
from app.modules.access.repositories.directory_repository import DirectoryRepository


class AdminService:
    def __init__(self, repository: AdminRepository, directory: DirectoryRepository):
        self.repository = repository
        self.directory = directory

    def users(self, offset: int, limit: int) -> DirectoryPage:
        return self.directory.users(offset, limit)

    def record_request(self, record: AuditRecord) -> None:
        self.repository.record_request(record)

    def timeline(self, trace: UUID) -> list[TimelineEvent]:
        return self.repository.timeline(trace)

    def audit_logs(self, query: AuditQuery) -> tuple[list[AuditEntry], int, dict[str, int]]:
        rows, boundary, counts = self.repository.audit_logs(query)
        return [explain(row) for row in rows], boundary, counts

    def logs(self, limit: int) -> list[Activity]:
        return self.repository.logs(limit)

    def analytics(self) -> dict[str, int]:
        return self.repository.analytics()

    def models(self) -> dict[str, bool]:
        return self.repository.models()

    def set_model(self, model: str, enabled: bool) -> None:
        self.repository.set_model(model, enabled)

    def grant(self, key: UUID, admin: UUID, account: UUID, amount: int) -> Decimal | None:
        return self.repository.grant(key, admin, account, amount)
