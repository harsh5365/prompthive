#!/bin/bash
set -eu

# Celery expects maximum,minimum. Validate all pools before starting any worker.
for setting in CELERY_EXECUTION_AUTOSCALE CELERY_MAINTENANCE_AUTOSCALE CELERY_INDEXING_AUTOSCALE; do
    if [[ ! ${!setting:-} =~ ^([1-9][0-9]*),([1-9][0-9]*)$ ]] ||
        (( BASH_REMATCH[1] < BASH_REMATCH[2] )); then
        echo "$setting must be max,min with max >= min >= 1" >&2
        exit 1
    fi
done

# Keep long model calls and indexing from blocking the outbox relay.
worker() {
    exec celery -A app.worker worker --hostname="$1@%h" -Q "$2" --autoscale="$3" -E -l INFO
}

worker execution execution "$CELERY_EXECUTION_AUTOSCALE" &
execution=$!
unset EXECUTION_ENCRYPTION_KEY PLATFORM_OPENAI_API_KEY PLATFORM_ANTHROPIC_API_KEY
worker maintenance maintenance,analytics,email "$CELERY_MAINTENANCE_AUTOSCALE" &
maintenance=$!
worker indexing indexing "$CELERY_INDEXING_AUTOSCALE" &
indexing=$!

shutdown() {
    kill -TERM "$execution" "$maintenance" "$indexing" 2>/dev/null || true
    wait
}
trap 'shutdown; exit 0' TERM INT
celery -A app.worker call maintenance.models
wait -n || true
shutdown
exit 1
