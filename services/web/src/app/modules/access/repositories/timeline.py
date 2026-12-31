"""Read recorded milestones only. Never expose prompt inputs, outputs or recipients."""

from uuid import UUID

from sqlalchemy import Connection, text

from app.modules.access.timeline_event import TimelineEvent


def timeline(db: Connection, trace: UUID) -> list[TimelineEvent]:
    rows = db.execute(text("""
        WITH requests AS (
            SELECT occurred_at, action, status, actor_id, job_id
            FROM analytics.audit_log WHERE correlation_id = :trace
        ), runs AS (
            SELECT DISTINCT job_id FROM requests WHERE action='POST /runs' AND job_id IS NOT NULL
        ), emails AS (
            SELECT DISTINCT job_id FROM requests
            WHERE action IN ('POST /runs/{run}/emails','POST /emails/{key}/retry') AND job_id IS NOT NULL
        ), steps AS (
            SELECT occurred_at, action, status, actor_id, 2 AS step FROM requests
            UNION ALL
            SELECT occurred_at, event_type, NULL, NULL, 1
            FROM analytics.event WHERE metadata->>'correlation_id' = CAST(:trace AS text)
            AND event_type IN ('prompt.created','prompt.revised','indexing.completed')
            UNION ALL
            SELECT t.at, t.event, NULL, NULL, t.step FROM runs
            JOIN execution.run r ON r.id=runs.job_id
            CROSS JOIN LATERAL (VALUES
                (r.created_at, 'run.queued', 0),
                (r.started_at, 'run.started', 3),
                (r.finished_at, 'run.' || r.status, 4)
            ) t(at,event,step)
            UNION ALL
            SELECT t.at, t.event, NULL, NULL, t.step FROM runs
            JOIN credits.run_charge c ON c.run_id=runs.job_id
            CROSS JOIN LATERAL (VALUES
                (c.created_at, 'credits.reserved', 1),
                (c.settled_at, CASE WHEN c.charged_usd=0 THEN 'credits.refunded'
                                   WHEN c.charged_usd<c.reserved_usd THEN 'credits.partial'
                                   ELSE 'credits.charged' END, 5)
            ) t(at,event,step)
            UNION ALL
            SELECT e.updated_at, 'email.' || e.status, NULL, NULL, 4
            FROM emails JOIN delivery.email e ON e.id=emails.job_id
        )
        SELECT occurred_at, action, status, actor_id FROM steps
        WHERE occurred_at IS NOT NULL ORDER BY occurred_at, step, action LIMIT 101
    """), {"trace": trace})
    return [TimelineEvent(*row) for row in rows]
