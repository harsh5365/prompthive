"""Run only via funded_smoke.sh against a disposable database."""

import json
import os
from decimal import Decimal
from time import monotonic, sleep
from uuid import uuid4

from compose_client import api, browser, login, send, site, token

if os.environ.get("FUNDED_FIXTURE") != "1":
    raise SystemExit("Use tests/funded_smoke.sh")

client = browser()
admin = token("admin")
user = token("user")
auth = send(client, site + "/auth/login", status=307)
send(client, login(client, auth, "user"), status=307)


def call(path, data=None, *, headers=user, method=None, status=200):
    response = send(
        client, api + path, method=method, status=status,
        headers={**headers, "Content-Type": "application/json"},
        data=json.dumps(data).encode() if data is not None else None,
    )
    return json.loads(response, parse_float=Decimal) if response else None


account = call("/me")["subject"]
call("/admin/credits", dict(signup=0, rate=1000000, cap=1, period="monthly"),
     headers=admin, method="PUT", status=204)
call("/admin/models/gpt-4.1-mini?enabled=true", headers=admin, method="PUT", status=204)
call(f"/admin/grants/{uuid4()}?account={account}&amount=1000", headers=admin, method="PUT")
prompt = call("/prompts", dict(title="Funded smoke", body="Hello {{name}}"), status=201)
body = dict(
    prompt_id=prompt["id"], version=prompt["version"], inputs={"name": "Alice"},
    settings=dict(provider="openai", model="gpt-4.1-mini", funding="platform"),
)
key_path = "/runs/keys/openai"
call(key_path, method="PUT", headers={**user, "X-Provider-Key": "fixture-personal-key"}, status=204)
call(key_path + "/validate", method="POST", status=204)
assert "Validate saved key" in send(client, site + "/prompts?view=settings")
assert not call("/runs")
assert Decimal(call("/credits")["balance"]) == 1000

for stop in (False, True):
    quote = call("/runs/estimate", body)
    key = call("/runs", body, status=202)["id"]
    path = "/runs/" + key
    emails = path + "/emails"
    call(emails, {"format": "link"}, status=202)
    deadline = monotonic() + 45
    partial = False
    with client.open("http://frontend:3000/prompts" + path, timeout=15) as stream:
        assert stream.headers.get_content_type() == "text/event-stream"
        for line in stream:
            assert monotonic() < deadline
            if not line.startswith(b"data: "):
                continue
            run = json.loads(line[6:], parse_float=Decimal)
            if not partial and run["status"] == "running" and run["output"] == "First":
                partial = True
                if stop:
                    call(path + "/cancel", method="POST", status=204)
    assert partial and run["status"] == ("cancelled" if stop else "completed"), run
    assert run["output"] == ("First" if stop else "First last")
    assert run["reserved_credits"] == quote["credits"]
    assert run["charged_credits"] == 12
    assert run["refunded_credits"] == quote["credits"] - 12
    assert call(path) == run
    call(path, headers=admin, status=404)
    wallet = call("/credits")
    assert Decimal(wallet["reserved"]) == 0
    assert Decimal(wallet["balance"]) == (976 if stop else 988)
    print(run["status"], "charged", run["charged_credits"], "refunded", run["refunded_credits"])
    if stop:
        for _ in range(20):
            if call(emails)[0]["status"] == "cancelled":
                break
            sleep(1)
        assert call(emails)[0]["status"] == "cancelled"
        continue

    other = "demo-admin@example.invalid"
    for recipient in (None, other):
        for mode in ("response", "link"):
            payload = dict(format=mode, recipient=recipient)
            one = call(emails, payload, status=202)
            assert call(emails, payload, status=202) == one
    call(emails, {"format": "link"}, headers=admin, status=404)
    call(emails, {"format": "response", "recipient": "a@b.com\r\nBcc:x@y.com"}, status=422)
    assert call(emails, headers=admin) == []
    for _ in range(50):
        rows = call(emails)
        if all(item["status"] == "sent" for item in rows):
            break
        sleep(1)
    assert len(rows) == 4 and all(item["status"] == "sent" for item in rows), rows
    assert sorted(item["attempts"] for item in rows) == [1, 1, 1, 2], rows
    for item in rows:
        link = "/emails/" + item["id"]
        call(link + "/retry", method="POST", status=404)
        reader, stranger = (admin, user) if item["recipient"] == other else (user, admin)
        call(link + "/result", headers=stranger, status=404)
        if item["format"] == "link":
            assert call(link + "/result", headers=reader) == {"output": "First last"}
        else:
            call(link + "/result", headers=reader, status=404)
    assert call(path) == run and call("/credits") == wallet
    print("All four delivery combinations passed with one SMTP retry and unchanged charge")

mailbox = "http://mailpit:8025/api/v1/"
messages = json.loads(send(client, mailbox + "messages"))
assert messages["total"] == 4
received = set()
for message in messages["messages"]:
    data = json.loads(send(client, mailbox + "message/" + message["ID"]))
    address = data["To"][0]["Address"]
    body = data["Text"].strip()
    if body == "First last":
        received.add((address, "response"))
    else:
        link = next(item for item in rows if item["format"] == "link" and item["recipient"] == address)
        assert body.endswith(site + "/prompts/results/" + link["id"])
        assert "First last" not in body
        received.add((address, "link"))
assert received == {(item["recipient"], item["format"]) for item in rows}
print("Mailpit captured exactly four messages, including both recipient-specific links")
