#!/bin/sh
# Run from the repository root. Keep all test data in a fresh Compose project.
set -eu
project="funded-$(python3 -c 'import secrets; print(secrets.token_hex(8))')"
EXECUTION_ENCRYPTION_KEY=$(python3 -c 'import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())')
export EXECUTION_ENCRYPTION_KEY

stack() {
    docker compose -p "$project" -f compose.yaml -f tests/funded.compose.yaml "$@"
}
trap 'stack down --volumes' EXIT
stack up -d --build --wait frontend workers scheduler
stack run --rm smoke python /tests/funded_smoke.py
test "$(stack exec -T workers sh -c 'wc -l < /tmp/provider-calls')" -eq 2
echo "Verified one provider call per run across completion, email retry and cancellation"
