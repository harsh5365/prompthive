"""Store Keycloak account identities as native UUIDs across features."""

from alembic import op

revision = "b99bd85f13c7"
down_revision = "504642163f30"

IDENTITIES = {
    "prompts.prompt": ("owner_id",),
    "prompts.creator": ("owner_id",),
    "prompts.saved": ("account_id",),
    "prompts.star": ("account_id",),
    "prompts.report": ("account_id",),
    "execution.preferences": ("actor",),
    "execution.prompt_settings": ("actor",),
    "execution.provider_key": ("actor",),
    "execution.run": ("actor",),
    "credits.balance": ("account_id",),
    "credits.signup": ("account_id",),
    "credits.admin_grant": ("admin_id", "account_id"),
    "credits.run_charge": ("account_id",),
}


def convert(target: str) -> None:
    # Both views inherit the account_id type. Preserve their definitions and
    # explicit grants, including reporting access provisioned outside Alembic.
    op.execute("""
        CREATE TEMP TABLE identity_views ON COMMIT DROP AS
        SELECT oid::regclass::text AS name, pg_get_viewdef(oid) AS definition,
            ARRAY(
                SELECT format('GRANT %s ON %s TO %s%s', privilege_type,
                    oid::regclass, CASE WHEN grantee = 0 THEN 'PUBLIC'
                        ELSE quote_ident(pg_get_userbyid(grantee)) END,
                    CASE WHEN is_grantable THEN ' WITH GRANT OPTION' ELSE '' END)
                FROM aclexplode(relacl) WHERE grantee <> relowner
            ) AS grants
        FROM pg_class WHERE oid IN ('credits.ledger'::regclass, 'analytics.balances'::regclass);
        DROP VIEW credits.ledger, analytics.balances;
        ALTER TABLE credits.run_charge DROP CONSTRAINT run_charge_account_id_fkey;
    """)
    for table, columns in IDENTITIES.items():
        if target == "uuid":
            # OIDC subjects are case-sensitive. Avoid silently merging distinct
            # identities whose strings would normalize to the same UUID.
            mismatch = " OR ".join(f"{c} <> {c}::uuid::text" for c in columns)
            op.execute(f"""
                LOCK TABLE {table} IN ACCESS EXCLUSIVE MODE;
                DO $$
                BEGIN
                    IF EXISTS (SELECT FROM {table} WHERE {mismatch}) THEN
                        RAISE EXCEPTION 'Noncanonical account ID in {table}';
                    END IF;
                END $$;
            """)
        changes = ", ".join(
            f"ALTER COLUMN {column} TYPE {target} USING {column}::{target}"
            for column in columns
        )
        op.execute(f"ALTER TABLE {table} {changes}")
    op.execute("""
        ALTER TABLE credits.run_charge ADD CONSTRAINT run_charge_account_id_fkey
            FOREIGN KEY (account_id) REFERENCES credits.balance(account_id);
        DO $$
        DECLARE
            item record;
            permission text;
        BEGIN
            FOR item IN SELECT * FROM identity_views LOOP
                EXECUTE format('CREATE VIEW %s AS %s', item.name, item.definition);
                FOREACH permission IN ARRAY item.grants LOOP
                    EXECUTE permission;
                END LOOP;
            END LOOP;
        END $$;
    """)


def upgrade() -> None:
    convert("uuid")


def downgrade() -> None:
    convert("text")
