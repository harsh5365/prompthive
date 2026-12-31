"""Expose only the metadata used by admin dashboards."""

from alembic import op

revision = "82ef7e8eba37"
down_revision = "42e6041d2d9d"


def upgrade() -> None:
    op.execute("""
        CREATE VIEW analytics.revisions AS
            SELECT v.prompt_id, v.version, v.created_at, p.owner_id AS creator_id,
                   coalesce(v.category, 'Uncategorized') AS category,
                   p.public AS currently_public
            FROM prompts.version v JOIN prompts.prompt p ON p.id=v.prompt_id;

        CREATE VIEW analytics.executions AS
            SELECT r.created_at, r.actor AS runner_id, v.creator_id, v.category,
                   r.prompt_id, r.version, r.status,
                   r.settings->>'provider' AS provider, r.settings->>'model' AS model,
                   r.settings->>'funding' AS funding, r.input_tokens, r.output_tokens,
                   r.estimated_usd, extract(epoch FROM r.finished_at-r.started_at) AS seconds
            FROM execution.run r JOIN analytics.revisions v USING (prompt_id, version);

        CREATE VIEW analytics.settlements AS
            SELECT settled_at, account_id AS runner_id, charged_usd,
                   charged_usd * credits_per_usd AS credits
            FROM credits.run_charge WHERE settled_at IS NOT NULL;

        CREATE VIEW analytics.deliveries AS
            SELECT created_at, status, attempts FROM delivery.email;

        CREATE VIEW analytics.engagement AS
            SELECT p.id AS prompt_id,
                   (SELECT count(*) FROM prompts.star WHERE prompt_id=p.id) AS stars,
                   (SELECT count(DISTINCT account_id) FROM prompts.saved WHERE prompt_id=p.id) AS savers
            FROM prompts.prompt p WHERE p.public;

        CREATE VIEW analytics.indexing AS
            SELECT occurred_at, attempts, finished_at-occurred_at AS delay
            FROM prompts.outbox WHERE queue='indexing'
    """)


def downgrade() -> None:
    op.execute("""
        DROP VIEW analytics.indexing, analytics.engagement, analytics.deliveries,
                  analytics.settlements, analytics.executions;
        DROP VIEW analytics.revisions
    """)
