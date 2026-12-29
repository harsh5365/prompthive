"""Queue result emails independently of execution and settlement."""

from alembic import op

revision = "37be66e19140"
down_revision = "24ec8279cd17"


def upgrade() -> None:
    op.execute("""
        CREATE SCHEMA delivery;
        CREATE TABLE delivery.email (
            id uuid PRIMARY KEY,
            run_id uuid NOT NULL REFERENCES execution.run(id) ON DELETE CASCADE,
            recipient varchar(254) NOT NULL,
            format text NOT NULL CHECK (format IN ('link','response')),
            status text NOT NULL DEFAULT 'queued' CHECK (status IN
                ('queued','sending','retrying','failed','sent','unknown','cancelled')),
            attempts integer NOT NULL DEFAULT 0,
            created_at timestamptz NOT NULL DEFAULT now(),
            next_attempt timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (run_id, recipient, format)
        );
        CREATE INDEX email_due ON delivery.email(next_attempt)
            WHERE status IN ('queued','retrying');
    """)


def downgrade() -> None:
    op.execute("DROP TABLE delivery.email; DROP SCHEMA delivery")
