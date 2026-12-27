#!/usr/bin/env bash
# Run one original drive, rebuild it from its recording alone, and run the rebuilt drive.
# Usage: pair.sh SIMULATION_IMAGE REBUILD_IMAGE CASE SIDE SHIFT NEW_FOLDER   (folder below runs/)
set -euo pipefail

simulation=$1 rebuild=$2 case=$3 side=$4 shift=$5 pair=$6
cd "$(dirname "$0")/../.."
mkdir -p "$(dirname "$pair")"
mkdir "$pair"

uv run -q python experiments/blocked_door/original.py "$case" "$pair/original" --side "$side" --shift="$shift"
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
uv run -q python experiments/blocked_door/judge.py "$case" "$pair"
