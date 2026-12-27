#!/usr/bin/env bash
# Run the tests of the server with a new database and a new storage, and remove both at the end.
set -euo pipefail
cd "$(dirname "$0")/.."
export REPRISE_DATABASE_PASSWORD=test REPRISE_STORE_KEY=test-key REPRISE_STORE_SECRET=test-secret-key REPRISE_READ_TOKEN=test-read
export REPRISE_DATABASE_PORT=5461 REPRISE_STORE_PORT=8461
compose=(docker compose -p reprise-test -f deploy/compose.yaml -f deploy/test.compose.yaml)
trap '"${compose[@]}" down -v --timeout 2 > /dev/null 2>&1' EXIT
"${compose[@]}" up -d --wait database store network
# The tests of the uploader need its program: UPLOADER=/path/to/reprise-uploader deploy/test.sh
export REPRISE_UPLOADER=${UPLOADER:-}
export REPRISE_DATABASE=postgresql://reprise:test@127.0.0.1:5461/reprise REPRISE_STORE=http://127.0.0.1:8461
for _ in $(seq 60); do curl -so /dev/null "$REPRISE_STORE" && break; sleep 0.5; done
uv run -q --extra server pytest tests/server "$@"
