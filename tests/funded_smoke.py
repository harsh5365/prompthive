"""Run only via funded_smoke.sh against a disposable database."""

import json
import os
from decimal import Decimal
from time import monotonic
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
