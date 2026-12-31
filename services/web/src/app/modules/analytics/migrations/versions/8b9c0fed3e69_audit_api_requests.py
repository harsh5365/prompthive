"""Audit API requests separately from aggregated prompt events."""

from alembic import op

revision = "8b9c0fed3e69"
down_revision = "37be66e19140"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE analytics.audit_log (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            occurred_at timestamptz NOT NULL DEFAULT now(),
            correlation_id uuid NOT NULL,
            actor_id uuid,
            action text NOT NULL,
            target_id uuid,
            status integer NOT NULL
        );
        CREATE INDEX audit_recent ON analytics.audit_log (occurred_at DESC, id DESC);
        CREATE INDEX audit_actor ON analytics.audit_log (actor_id, occurred_at DESC, id DESC);
        CREATE INDEX audit_trace ON analytics.audit_log (correlation_id)
    """)


def downgrade() -> None:
    op.execute("DROP TABLE analytics.audit_log")
