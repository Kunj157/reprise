#!/usr/bin/env bash
# Run one drive with a fault, rebuild it from its recording alone, and run the rebuilt drive.
# Usage: pair.sh NEW_FOLDER PLACE late SECONDS   or   pair.sh NEW_FOLDER PLACE jump X Y DEGREES
set -euo pipefail

pair=$1
cd "$(dirname "$0")/../.."
mkdir -p "$(dirname "$pair")"
mkdir "$pair"
image=$(cat sim/image.txt)
rebuild=$(docker build -q -f docker/rebuild.Dockerfile .)

uv run -q python experiments/sensor_faults/original.py "$pair/original" "${@:2}"
sim/run.sh "$image" "$pair/original/drive.osc" "$pair/original_run" || true

# This container gets the recording and nothing else.
mkdir "$pair/rebuilt"
recording=$(echo "$pair"/original_run/rosbag2_*)
docker run --rm --network none -u "$(id -u):$(id -g)" -v "$PWD/$recording:/recording:ro" \
  -v "$PWD/$pair/rebuilt:/out" "$rebuild" rebuild /recording /out
sim/run.sh "$image" "$pair/rebuilt/drive.osc" "$pair/rebuilt_run" || true
uv run -q python experiments/sensor_faults/judge.py "$pair"
