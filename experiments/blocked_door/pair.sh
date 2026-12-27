#!/usr/bin/env bash
# Run one original drive, rebuild it from its recording alone, and run the rebuilt drive.
# Usage: pair.sh SIMULATION_IMAGE CASE SIDE SHIFT APPEARS_AT NEW_FOLDER   (folder below runs/)
set -euo pipefail

simulation=$1 case=$2 side=$3 shift=$4 appears_at=$5 pair=$6
cd "$(dirname "$0")/../.."
mkdir -p "$(dirname "$pair")"
mkdir "$pair"

# Build it here, so that a pair never uses an old version of the rebuild.
rebuild=$(docker build -q -f docker/rebuild.Dockerfile .)

uv run -q python experiments/blocked_door/original.py "$case" "$pair/original" \
  --side "$side" --shift="$shift" --appears-at "$appears_at"
sim/run.sh "$simulation" "$pair/original/drive.osc" "$pair/original_run" || true

# This container gets the recording and nothing else.
mkdir "$pair/rebuilt" "$pair/cleared"
blind() {
  docker run --rm --network none -u "$(id -u):$(id -g)" -v "$PWD/$1:/recording:ro" -v "$PWD/$2:/out" \
    "$rebuild" rebuild /recording /out "${@:3}"
}
recording=$(echo "$pair"/original_run/rosbag2_*)
blind "$recording" "$pair/rebuilt"
sim/run.sh "$simulation" "$pair/rebuilt/drive.osc" "$pair/rebuilt_run" || true

if [ "$case" = closed ]; then
  blind "$recording" "$pair/cleared" --without-obstacles
  sim/run.sh "$simulation" "$pair/cleared/drive.osc" "$pair/cleared_run" || true
fi
uv run -q python experiments/blocked_door/judge.py "$case" "$pair" \
  --commit "$(git describe --always --dirty)" --image "$simulation"
