#!/usr/bin/env bash
# The whole way of one failure: the recorder saves it, Reprise cuts it, and the gate uses it.
# Usage: run.sh NEW_FOLDER   (NEW_FOLDER below runs/)
set -euo pipefail

work=$1
cd "$(dirname "$0")/../.."
mkdir -p "$work"
image=$(cat sim/image.txt)

# The fault: somebody enters a robot radius of 0.32 m. The robot has 0.22 m.
sed 's/robot_radius: 0.22/robot_radius: 0.32/' robot/nav2.yaml > "$work/faulty.yaml"
[ "$(grep -c 'robot_radius: 0.32' "$work/faulty.yaml")" = 2 ]

uv run -q python experiments/blocked_door/original.py wide "$work/original" --settings "$work/faulty.yaml"
docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD:/reprise" "$image" \
  experiments/recorder/drive.sh "$work/original/drive.osc" "$work/drive" > "$work/drive.txt" 2>&1 ||
  { tail -40 "$work/drive.txt"; exit 1; }

# From here on, only the file of the recorder counts.
files=("$work"/drive-failures/drive_*)
[ "${#files[@]}" = 1 ] && [ -d "${files[0]}" ] || { echo "The recorder must save one file."; exit 1; }
echo "### The recorder saved this failure"
uv run -q reprise end "${files[0]}"
echo "### Smaller steps"
uv run -q reprise minimize "${files[0]}" "$work/scenarios/field" --work "$work/minimize"

echo "### The good release"
uv run -q reprise gate "$work/scenarios" robot/nav2.yaml --work "$work/good"
echo "### The faulty release"
result=0
uv run -q reprise gate "$work/scenarios" "$work/faulty.yaml" --work "$work/faulty" || result=$?
# 1 says that the gate blocked the release. 2 says that the gate itself failed.
[ "$result" = 1 ] || { echo "The gate must block the faulty release, but its exit code is $result."; exit 1; }
