#!/usr/bin/env bash
# Run one scenario inside the image, check its recording and measure it.
# Usage: drive.sh SCENARIO NEW_OUTPUT_FOLDER
set -euo pipefail

scenario=$1
out=$2
mkdir -p "$(dirname "$out")"
# An old folder could hold the result of another run, so it must not exist.
mkdir "$out"

# The ROS setup files read variables that are not set.
set +u
source /opt/ros/jazzy/setup.bash
set -u

# Gazebo names its message group after the user. A user number without a name gives each program its own
# group, and then the programs do not find each other.
export GZ_PARTITION=reprise
export GZ_SIM_RESOURCE_PATH=/opt/ros/jazzy/share

(gz topic -e -t /stats > "$out/stats.txt" 2>/dev/null || true) &
stats=$!

start=$(date +%s)
result=0
ros2 run scenario_execution_ros scenario_execution_ros "$scenario" -o "$out" > "$out/log.txt" 2>&1 || result=$?
seconds=$(($(date +%s) - start))
kill "$stats" 2>/dev/null || true

# The runner reports success also when the recorder stops too early.
recording=complete
if ! metadata=$(cat "$out"/rosbag2_*/metadata.yaml 2>/dev/null); then
  recording=missing
elif grep -Eq '^ +message_count: 0$' <<< "$metadata"; then
  recording="topic without data"
fi
if [ "$recording" != complete ] && [ "$result" = 0 ]; then
  result=1
fi

# The settings of Nav2 belong to the recording.
settings=$(dirname "$scenario")/nav2.yaml
if [ "$recording" != missing ] && [ -f "$settings" ]; then
  cp "$settings" "$out"/rosbag2_*/
fi

# Simulated time divided by real time, from the first to the last sample.
speed=$(awk '
  $1 == "sim_time" || $1 == "real_time" { clock = $1; now[clock] = 0 }
  $1 == "sec:" { now[clock] += $2 }
  $1 == "nsec:" { now[clock] += $2 / 1e9 }
  /^real_time_factor/ {
    if (!samples++) { sim = now["sim_time"]; real = now["real_time"] }
    last_sim = now["sim_time"]; last_real = now["real_time"]
  }
  END { if (last_real > real) printf "%.2f", (last_sim - sim) / (last_real - real); else print "unknown" }
' "$out/stats.txt")
# This peak also holds the file cache.
memory=$(awk '{printf "%d", $1 / 1024 / 1024}' /sys/fs/cgroup/memory.peak 2>/dev/null || echo unknown)

printf '{"exit_code": %d, "recording": "%s", "seconds": %d, "simulation_speed": "%s", "peak_memory_mb": "%s"}\n' \
  "$result" "$recording" "$seconds" "$speed" "$memory" | tee "$out/measurement.json"
exit "$result"
