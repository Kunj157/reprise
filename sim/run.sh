#!/usr/bin/env bash
# Run one scenario in a new container with a network of its own.
# Usage: run.sh IMAGE SCENARIO NEW_OUTPUT_FOLDER   (paths inside this repository)
#
# ROS 2 and Gazebo find other programs through the network. On a shared network, two runs
# see each other's robots and mix their data. Without any network, Gazebo does not start everywhere.
set -euo pipefail

image=$1
scenario=$2
out=$3
cd "$(dirname "$0")/.."
mkdir -p runs

network=reprise-$(date +%s)-$$
docker network create "$network" > /dev/null
trap 'docker network rm "$network" > /dev/null' EXIT

docker run --rm --network "$network" -u "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD/sim:/reprise/sim:ro" -v "$PWD/runs:/reprise/runs" \
  "$image" sim/drive.sh "$scenario" "$out"
