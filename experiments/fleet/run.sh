#!/usr/bin/env bash
# A good release reaches all robots of a simulated fleet, and a faulty one goes back by itself.
# Usage: run.sh NEW_FOLDER   (NEW_FOLDER below runs/)
set -euo pipefail

work=$1
cd "$(dirname "$0")/../.."
mkdir -p "$work"
export REPRISE_DATABASE_PASSWORD=$(openssl rand -hex 24) REPRISE_STORE_KEY=$(openssl rand -hex 24)
export REPRISE_STORE_SECRET=$(openssl rand -hex 24) REPRISE_READ_TOKEN=$(openssl rand -hex 24)
export REPRISE_RELEASE_TOKEN=$(openssl rand -hex 24)
export REPRISE_DATABASE_PORT=5481 REPRISE_STORE_PORT=8481 REPRISE_SERVER_PORT=8482
compose=(docker compose -p reprise-fleet -f deploy/compose.yaml)
trap '"${compose[@]}" down -v --timeout 2 > /dev/null 2>&1' EXIT
"${compose[@]}" up -d --build --wait > "$work/compose.txt" 2>&1 || { tail -40 "$work/compose.txt"; exit 1; }

robots=()
for name in anna bert carl dora emil frida gustav hanna; do
  robots+=("$name=$("${compose[@]}" exec -T server reprise-server add-robot "$name" | tail -1)")
done
export REPRISE_ROBOTS=$(IFS=,; echo "${robots[*]}")

# The fault: somebody enters a robot radius of 0.32 m. The robot has 0.22 m.
cp robot/nav2.yaml "$work/good.yaml"
sed 's/robot_radius: 0.22/robot_radius: 0.32/' robot/nav2.yaml > "$work/faulty.yaml"
[ "$(grep -c 'robot_radius: 0.32' "$work/faulty.yaml")" = 2 ]

# This gate knows only a free way, so the fault passes it. The fleet meets a box in the door.
uv run -q python experiments/fleet/free_way.py "$work/scenarios/free-way"
for release in good faulty; do
  echo "### The gate and the $release release"
  uv run -q reprise gate "$work/scenarios" "$work/$release.yaml" --work "$work/gate-$release" --report "$work/$release.json"
done
echo "### The good release 2.4.0"
uv run -q python experiments/fleet/fleet.py http://127.0.0.1:8482 scenarios/wide-door 2.4.0 "$work/good.yaml" "$work/good.json" "$work/fleet-good"
jq -e '.rollout.state == "done" and ([.robots[]] | all(. == "2.4.0"))' "$work/fleet-good/end.json"
echo "### The faulty release 2.5.0"
uv run -q python experiments/fleet/fleet.py http://127.0.0.1:8482 scenarios/wide-door 2.5.0 "$work/faulty.yaml" "$work/faulty.json" "$work/fleet-faulty"
jq -e '.rollout.state == "rolled back" and .rollout.stage == 0 and ([.robots[]] | all(. == "2.4.0"))' "$work/fleet-faulty/end.json"
curl -sf -H "Authorization: Bearer $REPRISE_READ_TOKEN" http://127.0.0.1:8482/rollouts > "$work/rollouts.json"

echo "### The gate that also knows the failure"
result=0
uv run -q reprise gate scenarios "$work/faulty.yaml" --only wide-door --work "$work/gate-after" || result=$?
[ "$result" = 1 ] || { echo "The gate must block the faulty release now, but its exit code is $result."; exit 1; }
