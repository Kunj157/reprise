#!/usr/bin/env bash
# Build the recorder inside the image, and let it run next to the recording of the scenario.
# Usage: drive.sh SCENARIO NEW_OUTPUT_FOLDER   (runs inside the image)
set -euo pipefail

scenario=$1 out=$2
build=$out-build
mkdir -p "$build"
set +u
source /opt/ros/jazzy/setup.bash
set -u
cd /reprise
cmake -S recorder -B "$build" -DCMAKE_BUILD_TYPE=Release > "$build/log.txt" 2>&1 || { cat "$build/log.txt"; exit 1; }
cmake --build "$build" -j "$(nproc)" 2>&1 | tail -40
ctest --test-dir "$build" --output-on-failure

"$build/recorder" --ros-args -p use_sim_time:=true -p "folder:=$out-failures" -p min_free_megabytes:=100 \
  -p "settings_file:=$(dirname "$scenario")/nav2.yaml" > "$build/recorder.txt" 2>&1 &
recorder=$!
trap 'kill "$recorder" 2>/dev/null || true; cat "$build/recorder.txt"' EXIT
sim/drive.sh "$scenario" "$out"
sleep 3
