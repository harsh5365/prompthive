"""Local Keycloak fixtures. Keep generated credentials outside version control."""

import json
import os
import secrets
from pathlib import Path
from uuid import UUID

import httpx

ACCOUNTS = Path(__file__).with_name("accounts.json")
HOST = "http://127.0.0.1:8080"
REALM = "/admin/realms/prompt-manager"


def credentials(count: int) -> dict[str, str]:
    if not ACCOUNTS.exists():
        with open(ACCOUNTS, "x", opener=lambda path, flags: os.open(path, flags, 0o600)) as out:
            json.dump({
                f"hive-seed-{i:04}": secrets.token_urlsafe(24) for i in range(1, count + 1)
            }, out, indent=2)
    accounts = json.loads(ACCOUNTS.read_text())
    if len(accounts) != count:
        raise ValueError(f"Use --users {len(accounts)} to match the existing dataset.")
    return accounts


def authorize(client: httpx.Client) -> None:
    response = client.post("/realms/master/protocol/openid-connect/token", data={
        "client_id": "admin-cli", "grant_type": "password", "username": "admin",
        "password": os.environ["KEYCLOAK_ADMIN_PASSWORD"],
    }).raise_for_status()
    client.headers["Authorization"] = "Bearer " + response.json()["access_token"]


def users(count: int) -> dict[str, UUID]:
    with httpx.Client(base_url=HOST, timeout=30, trust_env=False) as client:
        authorize(client)
        path = REALM + "/users"
        existing = client.get(path, params={
            "username": "hive-seed-", "max": 2000,
        }).raise_for_status().json()
        by_name = {row["username"]: row for row in existing}
        if by_name and not ACCOUNTS.exists():
            raise RuntimeError("Seed accounts already exist. Restore the original private accounts.json.")
        accounts = credentials(count)
        result: dict[str, UUID] = {}
        for i, (name, password) in enumerate(accounts.items(), 1):
            if name != f"hive-seed-{i:04}":
                raise ValueError("Unexpected account name in accounts.json")
            email = f"{name}@example.invalid"
            if name in by_name:
                if by_name[name].get("email") != email:
                    raise ValueError(f"Account collision for {name}")
                result[name] = UUID(by_name[name]["id"])
                continue
            profile = {
                "username": name, "email": email, "emailVerified": True, "enabled": True,
                "firstName": "Hive", "lastName": f"Tester {i}",
                "credentials": [{"type": "password", "temporary": False, "value": password}],
            }
            response = client.post(path, json=profile)
            if response.status_code == 401:
                authorize(client)
                response = client.post(path, json=profile)
            response.raise_for_status()
            result[name] = UUID(response.headers["Location"].rsplit("/", 1)[1])
            if i % 50 == 0:
                print(f"Keycloak accounts ready: {i}/{count}", flush=True)
        return result
