"""Link requests to background work and record safe diagnostic fields."""

from alembic import op

revision = "42e6041d2d9d"
down_revision = "8b9c0fed3e69"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE analytics.audit_log
          ADD COLUMN duration_ms bigint CHECK (duration_ms >= 0),
          ADD COLUMN error_code text,
          ADD COLUMN job_id uuid
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE analytics.audit_log
          DROP COLUMN duration_ms, DROP COLUMN error_code, DROP COLUMN job_id
    """)
