"""Index personal prompts by latest save, breaking ties by prompt ID."""

from alembic import op

revision = "24ec8279cd17"
down_revision = "b99bd85f13c7"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE prompts.prompt ADD COLUMN saved_at timestamptz;
        UPDATE prompts.prompt p SET saved_at = v.created_at
        FROM prompts.version v WHERE (p.id,p.version) = (v.prompt_id,v.version);
        ALTER TABLE prompts.prompt ALTER COLUMN saved_at SET NOT NULL,
            ALTER COLUMN saved_at SET DEFAULT now();
        CREATE INDEX prompt_owner_saved ON prompts.prompt(owner_id, saved_at DESC, id DESC);
        DROP INDEX prompts.prompt_owner;
    """)


def downgrade() -> None:
    op.execute("""
        CREATE INDEX prompt_owner ON prompts.prompt(owner_id);
        DROP INDEX prompts.prompt_owner_saved;
        ALTER TABLE prompts.prompt DROP COLUMN saved_at;
    """)
