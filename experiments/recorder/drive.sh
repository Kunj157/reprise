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
colcon --log-base "$build/log" build --base-paths recorder --build-base "$build/build" --install-base "$build/install"
colcon --log-base "$build/log" test --base-paths recorder --build-base "$build/build" \
  --install-base "$build/install" --return-code-on-test-failure --event-handlers console_direct+
set +u
source "$build/install/setup.bash"
set -u

ros2 run reprise_recorder recorder --ros-args -p use_sim_time:=true -p "folder:=$out-failures" -p min_free_megabytes:=100 \
  -p "settings_file:=$(dirname "$scenario")/nav2.yaml" > "$build/recorder.txt" 2>&1 &
recorder=$!
trap 'pkill -INT -P "$recorder" 2>/dev/null; wait "$recorder" || true; cat "$build/recorder.txt"' EXIT
sim/drive.sh "$scenario" "$out"
sleep 3
