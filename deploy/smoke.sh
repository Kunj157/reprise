#!/usr/bin/env bash
# Build the server, start all of it, and send one recording through it. It removes everything at the end.
set -euo pipefail
cd "$(dirname "$0")/.."
export REPRISE_DATABASE_PASSWORD=smoke REPRISE_STORE_KEY=smoke-key REPRISE_STORE_SECRET=smoke-secret-key REPRISE_READ_TOKEN=smoke-read
export REPRISE_DATABASE_PORT=5462 REPRISE_STORE_PORT=8462 REPRISE_SERVER_PORT=8463 REPRISE_STORE_PUBLIC=http://127.0.0.1:8462
compose=(docker compose -p reprise-smoke -f deploy/compose.yaml)
work=$(mktemp -d)
end() {
  result=$?
  [ "$result" = 0 ] || "${compose[@]}" logs --tail 40 server
  "${compose[@]}" down -v --rmi local --timeout 2 > /dev/null 2>&1
  rm -rf "$work"
}
trap end EXIT
"${compose[@]}" up -d --build --wait --quiet-pull
token=$("${compose[@]}" exec -T server reprise-server add-robot anna)
PYTHONPATH=tests uv run -q python - "$work/drive.mcap" <<'PYTHON'
import sys
from pathlib import Path

from bags import empty_map, result, step, write

write(Path(sys.argv[1]), [
    (1.0, empty_map()),
    (2.0, step("ComputePathToPose", "FAILURE")),
    (3.0, result("aborted")),
])
PYTHON
python3 deploy/smoke.py http://127.0.0.1:8463 "$token" "$REPRISE_READ_TOKEN" "$work/drive.mcap"
# The recording is still there after a new start.
"${compose[@]}" restart server > /dev/null 2>&1
"${compose[@]}" up -d --wait server > /dev/null 2>&1
curl -fsS -H "Authorization: Bearer $REPRISE_READ_TOKEN" http://127.0.0.1:8463/recordings | grep -q '"state":"stored"'
echo "Still there after a restart."
curl -fsS http://127.0.0.1:8463/app/ | grep -q '<div id="root">'
echo "The web app is in the container."
