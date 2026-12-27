#!/usr/bin/env bash
# Start a server with demo drives, test the web app in a browser, and build the stored copy for the public page.
# Usage: demo.sh DRIVES   (DRIVES as in demo.py). The stored copy is then in web/dist.
set -euo pipefail
drives=$(realpath "$1")
cd "$(dirname "$0")/.."
export REPRISE_DATABASE_PASSWORD=demo REPRISE_STORE_KEY=demo REPRISE_STORE_SECRET=demo REPRISE_READ_TOKEN=demo
export REPRISE_RELEASE_TOKEN=demo-release
export REPRISE_DATABASE_PORT=5471 REPRISE_STORE_PORT=8471 REPRISE_SERVER_PORT=8472
export REPRISE_STORE_PUBLIC=http://127.0.0.1:8471
compose=(docker compose -p reprise-demo -f "$PWD/deploy/compose.yaml")
copy=
end() {
  result=$?
  [ "$result" = 0 ] || "${compose[@]}" logs --tail 40 server
  "${compose[@]}" down -v --timeout 2 > /dev/null 2>&1
  [ -z "$copy" ] || kill "$copy"
}
trap end EXIT
"${compose[@]}" up -d --build --wait --quiet-pull
robots=
for name in anna bert carl dora emil frida gustav hanna; do
  robots+=",$name=$("${compose[@]}" exec -T server reprise-server add-robot "$name" | tail -1)"
done
robots+=",simulator=$("${compose[@]}" exec -T server reprise-server add-robot simulator --no-releases | tail -1)"
rm -rf web/public/data
REPRISE_ROBOTS=${robots#,} python3 scripts/demo.py http://127.0.0.1:8472 "$drives" web/public/data
cd web
npm ci --no-audit --no-fund
[ -n "${REPRISE_CHROME:-}" ] || npx playwright install --with-deps chromium
REPRISE_APP=http://127.0.0.1:8472/app/ npx playwright test
# The same tests, but with stored answers and without a server.
VITE_STORED=1 npm run build
python3 -m http.server 8473 --bind 127.0.0.1 --directory dist > /dev/null 2>&1 &
copy=$!
sleep 1
REPRISE_APP=http://127.0.0.1:8473/ REPRISE_STORED=1 npx playwright test
