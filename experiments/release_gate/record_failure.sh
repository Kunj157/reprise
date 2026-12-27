#!/usr/bin/env bash
# Record how a faulty robot release refuses a door that is wide enough, and cut the failure to a scenario.
# Usage: record_failure.sh NEW_SCENARIO_FOLDER NEW_FOLDER   (NEW_FOLDER below runs/)
set -euo pipefail

scenario=$1 work=$2
cd "$(dirname "$0")/../.."
mkdir -p "$work"

# The fault: somebody enters a robot radius of 0.32 m. The robot has 0.22 m.
sed 's/robot_radius: 0.22/robot_radius: 0.32/' robot/nav2.yaml > "$work/faulty.yaml"
[ "$(grep -c 'robot_radius: 0.32' "$work/faulty.yaml")" = 2 ]

uv run -q python experiments/blocked_door/original.py wide "$work/original" --settings "$work/faulty.yaml"
sim/run.sh "$(cat sim/image.txt)" "$work/original/drive.osc" "$work/original_run"
uv run -q reprise end "$work"/original_run/rosbag2_*
uv run -q reprise minimize "$work"/original_run/rosbag2_* "$scenario" --work "$work/minimize"
