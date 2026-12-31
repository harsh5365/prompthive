from dataclasses import asdict
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Engine, text

from app.modules.access.activity import Activity
from app.modules.access.audit_entry import AuditEntry
from app.modules.access.audit_query import AuditQuery
from app.modules.access.timeline_event import TimelineEvent
from app.modules.access.audit_record import AuditRecord
from app.modules.access.outcomes import CODES
from app.modules.access.repositories.timeline import timeline

AUDIT_SOURCE = """
    FROM analytics.audit_log a
    LEFT JOIN execution.run r ON a.action='POST /runs' AND r.id=a.job_id
    LEFT JOIN delivery.email e ON a.action IN ('POST /runs/{run}/emails', 'POST /emails/{key}/retry')
        AND e.id=a.job_id
    WHERE
"""
JOB_ISSUE = "(coalesce(r.status, '') = 'failed' OR coalesce(e.status, '') IN ('failed','unknown'))"
OUTCOMES = {
    "issues": f"(a.status >= 400 OR {JOB_ISSUE})",
    "attention": f"(a.status >= 500 OR {JOB_ISSUE})",
    "success": f"(a.status < 300 AND NOT {JOB_ISSUE})",
    "changes": "a.action NOT LIKE 'GET %'",
}


class SQLAdminRepository:
    def __init__(self, engine: Engine):
        self.engine = engine

    def record_request(self, record: AuditRecord) -> None:
        with self.engine.begin() as db:
            db.execute(text("""
                INSERT INTO analytics.audit_log
                    (correlation_id, actor_id, action, target_id, status, duration_ms, error_code, job_id)
                VALUES
                    (:correlation_id, :actor_id, :action, :target_id, :status, :duration_ms, :error_code, :job_id)
            """), asdict(record))

    def timeline(self, trace: UUID) -> list[TimelineEvent]:
        with self.engine.connect() as db:
            return timeline(db, trace)

    def audit_logs(self, query: AuditQuery) -> tuple[list[AuditEntry], int, dict[str, int]]:
        filters = ["a.id <= :snapshot"]
        if query.actor_id is not None:
            filters.append("actor_id = :actor")
        if query.correlation_id is not None:
            filters.append("correlation_id = :trace")
        if query.start:
            filters.append("a.occurred_at >= (CAST(:start AS date) AT TIME ZONE 'UTC')")
        if query.end:
            filters.append("a.occurred_at < ((CAST(:end AS date) + 1) AT TIME ZONE 'UTC')")
        if query.search:
            filters.append("""
                (actor_id = ANY(:users) OR action = ANY(:actions)
                 OR strpos(lower(concat_ws(' ', action, actor_id, correlation_id, target_id, a.status, a.error_code)),
                           lower(:search)) > 0)
            """)
        with self.engine.connect() as db:
            # Opening the audit page creates more requests. Keep them off subsequent pages.
            boundary = query.snapshot
            if boundary is None:
                boundary = db.scalar(text("SELECT coalesce(max(id), 0) FROM analytics.audit_log"))
            params = dict(
                snapshot=boundary, actor=query.actor_id, trace=query.correlation_id,
                users=query.matching_users, actions=query.matching_actions, search=query.search,
                limit=query.limit + 1, offset=query.offset, start=query.start, end=query.end,
            )
            counts = {}
            if query.summary:
                totals = ["count(*) AS total"] + [
                    f"count(*) FILTER (WHERE {OUTCOMES[key]}) AS {key}"
                    for key in ("success", "issues", "attention")
                ]
                statement = "SELECT " + ", ".join(totals) + AUDIT_SOURCE + " AND ".join(filters)
                counts = dict(db.execute(text(statement), params).mappings().one())
            if query.show != "all":
                filters.append(OUTCOMES[query.show])
            rows = db.execute(text("""
                SELECT a.occurred_at, a.correlation_id, a.actor_id, a.action, a.target_id, a.status,
                       a.duration_ms, a.error_code, a.job_id, coalesce(r.status, e.status) AS job_status,
                       r.error AS run_error, e.attempts
            """ + AUDIT_SOURCE + " AND ".join(filters) + """
                ORDER BY a.occurred_at DESC, a.id DESC LIMIT :limit OFFSET :offset
            """), params)
            entries = []
            for row in rows.mappings():
                fields = dict(row)
                run_error = fields.pop("run_error")
                attempts = fields.pop("attempts")
                if fields["job_status"] == "unknown":
                    fields["error_code"] = "email_unknown"
                elif fields["job_status"] == "failed":
                    if attempts is None:
                        fields["error_code"] = CODES.get(run_error, "run_failed")
                    else:
                        fields["error_code"] = "email_exhausted" if attempts >= 5 else "email_failed"
                entries.append(AuditEntry(**fields))
            return entries, boundary, counts

    def logs(self, limit: int) -> list[Activity]:
        with self.engine.connect() as db:
            rows = db.execute(text("""
                SELECT occurred_at, event_type, metadata->>'actor', metadata->>'category',
                       metadata->>'correlation_id'
                FROM analytics.event ORDER BY occurred_at DESC, id DESC LIMIT :limit
            """), {"limit": limit})
            return [Activity(*row) for row in rows]

    def analytics(self) -> dict[str, int]:
        with self.engine.connect() as db:
            return dict(
                db.execute(
                    text("""
                SELECT event_type, count(*) FROM analytics.event GROUP BY event_type
            """)
                ).all()
            )

    def models(self) -> dict[str, bool]:
        with self.engine.connect() as db:
            return dict(
                db.execute(
                    text("SELECT model, enabled FROM credits.platform_model")
                ).all()
            )

    def set_model(self, model: str, enabled: bool) -> None:
        with self.engine.begin() as db:
            db.execute(
                text("""
                INSERT INTO credits.platform_model VALUES (:model,:enabled)
                ON CONFLICT (model) DO UPDATE SET enabled=excluded.enabled
            """),
                {"model": model, "enabled": enabled},
            )

    def grant(self, key: UUID, admin: UUID, account: UUID, amount: int) -> Decimal | None:
        params = {"key": key, "admin": admin, "account": account, "amount": amount}
        with self.engine.begin() as db:
            created = db.scalar(
                text("""
                INSERT INTO credits.admin_grant (id,admin_id,account_id,amount)
                VALUES (:key,:admin,:account,:amount)
                ON CONFLICT DO NOTHING RETURNING true
            """),
                params,
            )
            if not created:
                return db.scalar(
                    text("""
                    SELECT amount FROM credits.balance WHERE account_id=:account
                    AND EXISTS (SELECT 1 FROM credits.admin_grant
                        WHERE id=:key AND admin_id=:admin AND account_id=:account AND amount=:amount)
                """),
                    params,
                )
            return db.scalar(
                text("""
                INSERT INTO credits.balance VALUES (:account,:amount)
                ON CONFLICT (account_id) DO UPDATE
                SET amount=credits.balance.amount+excluded.amount RETURNING amount
            """),
                params,
            )
