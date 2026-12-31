from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from app.modules.access import require_admin
from app.modules.access.activity import Activity
from app.modules.access.audit_entry import AuditEntry
from app.modules.access.audit_query import AuditQuery
from app.modules.access.timeline_event import TimelineEvent
from app.modules.access.directory_page import DirectoryPage
from app.modules.access.entities import Account
from app.modules.access.errors import DirectoryUnavailable
from app.modules.access.services.admin_service import AdminService


router = APIRouter(
    prefix="/admin", tags=["administration"], dependencies=[Depends(require_admin)]
)


def service(request: Request) -> AdminService:
    return request.app.state.admin


Admin = Annotated[AdminService, Depends(service)]


@router.get("/users")
def users(
    admin: Admin,
    offset: Annotated[int, Query(ge=0, le=2**31 - 1)] = 0,
    limit: Annotated[int, Query(ge=0, le=100)] = 25,
) -> DirectoryPage:
    try:
        return admin.users(offset, limit)
    except DirectoryUnavailable as error:
        raise HTTPException(503, "User directory unavailable") from error


@router.get("/audit/{trace}/timeline")
def audit_timeline(trace: UUID, admin: Admin) -> list[TimelineEvent]:
    return admin.timeline(trace)


@router.get("/audit")
def audit_logs(
    admin: Admin,
    response: Response,
    actor_id: UUID | None = None,
    offset: Annotated[int, Query(ge=0, le=2**31 - 1)] = 0,
    snapshot: Annotated[int | None, Query(ge=0, le=2**63 - 1)] = None,
    start: date | None = None,
    end: date | None = None,
    summary: bool = False,
    show: Literal["all", "issues", "success", "changes", "attention"] = "all",
    search: Annotated[str, Query(max_length=100)] = "",
    matching_users: Annotated[list[UUID], Query(max_length=100)] = [],
    matching_actions: Annotated[list[str], Query(max_length=100)] = [],
    correlation_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[AuditEntry]:
    if start and end and start > end:
        raise HTTPException(422, "Start date must be on or before end date")
    query = AuditQuery(
        limit, offset, snapshot, actor_id, correlation_id, show, search.strip(),
        matching_users, matching_actions, start, end, summary,
    )
    rows, boundary, counts = admin.audit_logs(query)
    for key, count in counts.items():
        response.headers[f"X-Audit-{key}"] = str(count)
    response.headers["X-Audit-Snapshot"] = str(boundary)
    response.headers["X-Has-More"] = "true" if len(rows) > limit else "false"
    return rows[:limit]


@router.get("/logs")
def logs(admin: Admin, limit: Annotated[int, Query(ge=1, le=100)] = 50) -> list[Activity]:
    return admin.logs(limit)


@router.get("/analytics")
def analytics(admin: Admin) -> dict[str, int]:
    return admin.analytics()


@router.get("/models")
def models(admin: Admin) -> dict[str, bool]:
    return admin.models()


@router.put("/models/{model}", status_code=204)
def set_model(model: str, enabled: bool, admin: Admin) -> None:
    admin.set_model(model, enabled)


@router.put("/grants/{key}")
def grant(
    key: UUID,
    account: UUID,
    amount: Annotated[int, Query(gt=0, le=2**63 - 1)],
    actor: Annotated[Account, Depends(require_admin)],
    admin: Admin,
) -> Decimal:
    balance = admin.grant(key, actor.subject, account, amount)
    if balance is None:
        raise HTTPException(409, "Grant ID already used")
    return balance
