# Local demo data

Start the [Compose stack](../README.md) and run this command from the repository root.

```sh
uv run --project services/web --env-file .env python demo-data/seed.py
```

The defaults create 500 regular Keycloak accounts and 10,000 prompts. Each user owns 16 public and four private prompts. Titles combine 100 topics, 10 formats and 10 audiences. Each prompt has system and user messages, two input variables, a category and tags. The timestamps span about 90 days.

## Sign in and browse

Open [PromptHive](http://127.0.0.1:3000). Sign in as `hive-seed-0001` through `hive-seed-0500`. Each account's password is in `demo-data/accounts.json`. Keep this generated file private. Git ignores it. Existing demo logins still work.

Search for `hive-demo` in the workspace to see the fixtures. Try a narrower phrase such as `query optimization` to avoid rendering thousands of cards.

## Repeat runs

On a fresh setup, choose the dataset size with `--users 100 --prompts 2000`. The generator supports 1–1,000 users and up to 10,000 prompts. Keep the same user count on repeat runs. Increasing the prompt count adds missing rows. Decreasing it leaves existing data intact.

- `users.py` creates accounts through the local Keycloak admin API. It skips existing accounts and never resets passwords. Keep the original credential file for future runs.
- `templates.py` defines prompt content. Keep the ordering stable when extending a seeded dataset.
- `seed.py` validates templates against the API schema, then bulk loads creators, prompts and first versions into local PostgreSQL in one transaction. Stable prompt IDs prevent duplicates and preserve edits. If loading fails, Keycloak accounts remain available for a retry.

Bulk loading skips the outbox, analytics events, Ollama and Elasticsearch indexing. SQL discovery and library views work immediately. Elasticsearch-only search excludes untouched seed prompts. Editing a prompt in the app schedules normal indexing for its new version.
