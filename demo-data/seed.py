"""Seed an existing local PromptHive Compose stack without scheduling AI jobs."""

import argparse
import os
from datetime import UTC, datetime, timedelta
from uuid import NAMESPACE_URL, UUID, uuid5

import psycopg
from psycopg.types.json import Jsonb

from app.modules.prompts.schemas import Draft
from templates import AUDIENCES, FORMATS, catalog
from users import users


def seed(db: psycopg.Connection, owners: dict[str, UUID],
         rows: list[tuple[str, str, str, str]]) -> int:
    now = datetime.now(UTC)
    names = list(owners)
    with db.cursor() as cur:
        cur.execute("""
            CREATE TEMP TABLE seed_prompts (
                id uuid PRIMARY KEY, owner_id uuid, public boolean, created_at timestamptz,
                title text, body text, messages jsonb, tags text[], category text
            ) ON COMMIT DROP
        """)
        with cur.copy("COPY seed_prompts FROM STDIN") as stream:
            for i, (category, topic, form, audience) in enumerate(rows):
                cycle, index = divmod(i, len(names))
                owner = owners[names[index]]
                key = uuid5(NAMESPACE_URL, f"prompthive.local/demo-data/v1/{i}")
                draft = Draft(
                    title=f"{form} on {topic} for {audience}",
                    messages=(
                        {"role": "system", "content": f"Write for {audience}. {AUDIENCES[audience]}"},
                        {"role": "user", "content": (
                            f"Focus on {topic}. {FORMATS[form]}\n"
                            "Context: {{context}}\nGoal: {{goal}}"
                        )},
                    ),
                    tags=("hive-demo", category, form.lower(), audience),
                    public=(cycle + index) % 5 != 0,
                )
                messages = draft.model_dump(mode="json")["messages"]
                created = now - timedelta(minutes=(i * 7919) % 129600)
                stream.write_row((key, owner, draft.public, created, draft.title,
                                  "\n".join(m["content"] for m in messages),
                                  Jsonb(messages), list(draft.tags), category))

        cur.execute("""
            SELECT 1 FROM seed_prompts s JOIN prompts.prompt p USING (id)
            WHERE p.owner_id <> s.owner_id LIMIT 1
        """)
        if cur.fetchone():
            raise ValueError("Seed ownership changed. Check the realm and original user count.")
        cur.executemany("""
            INSERT INTO prompts.creator (owner_id, handle) VALUES (%s, %s)
            ON CONFLICT (owner_id) DO NOTHING
        """, [(owner, name) for name, owner in owners.items()])
        cur.execute("""
            WITH added AS (
                INSERT INTO prompts.prompt (id, owner_id, public, version, published_at, saved_at)
                SELECT id, owner_id, public, 1, CASE WHEN public THEN created_at END, created_at
                FROM seed_prompts ON CONFLICT (id) DO NOTHING RETURNING id
            )
            INSERT INTO prompts.version
                (prompt_id, version, title, body, created_at, messages, tags, category)
            SELECT id, 1, title, body, created_at, messages, tags, category
            FROM seed_prompts JOIN added USING (id)
        """)
        return cur.rowcount


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--users", type=int, default=500)
    parser.add_argument("--prompts", type=int, default=10000)
    args = parser.parse_args()
    rows = catalog()
    if not 1 <= args.users <= 1000 or not args.users <= args.prompts <= len(rows):
        parser.error(f"Choose 1–1000 users and between one prompt per user and {len(rows)} prompts.")
    with psycopg.connect(host="127.0.0.1", port=5432, user="tasks", dbname="tasks",
                         password=os.environ["POSTGRES_PASSWORD"], autocommit=True) as db:
        if not db.execute("""
            SELECT 1 FROM information_schema.columns
            WHERE table_schema='prompts' AND table_name='prompt'
              AND column_name='saved_at'
        """).fetchone():
            raise RuntimeError("Apply pending database migrations before seeding.")
        owners = users(args.users)
        with db.transaction():
            added = seed(db, owners, rows[:args.prompts])
    print(f"{len(owners)} users ready. Added {added} prompts. Skipped {args.prompts - added} existing.")


if __name__ == "__main__":
    main()
