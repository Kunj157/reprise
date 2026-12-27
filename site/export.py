"""Make the data of the page from pairs of recordings. Each number comes from a recording or a world file."""

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from reprise.geometry import Pose
from reprise.recording import Recording, read
from reprise.signature import STEPS

EVERY = 1  # keep each scan
STEP = 3  # keep each third laser point


def drive(run: Path, world: dict[str, Any]) -> dict[str, Any]:
    [bag] = run.glob("rosbag2_*")
    recording = read(bag)
    assert recording.goal_time is not None
    assert recording.result_time is not None
    zero, end = recording.goal_time, recording.result_time
    frames = []
    for scan in recording.scans[::EVERY]:
        pose = recording.robot_at(scan.time)
        if pose is None or not zero <= scan.time <= end:
            continue
        eye = pose.then(recording.scanner_on_robot)
        angles = eye.yaw + scan.first_angle + np.arange(len(scan.ranges)) * scan.angle_step
        seen = np.flatnonzero(np.isfinite(scan.ranges))[::STEP]
        x = eye.x + scan.ranges[seen] * np.cos(angles[seen])
        y = eye.y + scan.ranges[seen] * np.sin(angles[seen])
        points = np.column_stack((x, y)).ravel()
        frames.append(
            {
                "t": round(scan.time - zero, 2),
                "pose": [round(pose.x, 3), round(pose.y, 3), round(pose.yaw, 3)],
                "scan": [round(value * 100) for value in points.tolist()],  # centimetres
            }
        )
    return {
        "walls": [_box(wall) for wall in world["walls"]],
        "box": _box(world["obstacles"][0]["box"]) if world["obstacles"] else None,
        "box_seen": _box_seen(recording, world, zero),
        "goal": [world["goal"]["x"], world["goal"]["y"]],
        "result": recording.result,
        "seconds": round(end - zero, 1),
        "failure": _failure(recording, zero),
        "frames": frames,
    }


def _box(box: dict[str, Any]) -> list[float]:
    pose = box["pose"]
    return [round(value, 3) for value in (pose["x"], pose["y"], pose["yaw"], box["length"], box["width"])]


def _failure(recording: Recording, zero: float) -> dict[str, Any] | None:
    for change in recording.steps:
        if change.state == "FAILURE" and change.step in STEPS:
            place = recording.robot_at(change.time)
            if place:
                position = [round(place.x, 3), round(place.y, 3)]
                return {"t": round(change.time - zero, 2), "step": STEPS[change.step], "place": position}
    return None


def _box_seen(recording: Recording, world: dict[str, Any], zero: float) -> float | None:
    """Return the first time when at least 5 laser points lie on the box."""
    if not world["obstacles"]:
        return None
    box = world["obstacles"][0]["box"]
    middle = Pose(**box["pose"])
    for scan in recording.scans:
        robot = recording.robot_at(scan.time)
        if robot is None:
            continue
        eye = robot.then(recording.scanner_on_robot)
        angles = eye.yaw + scan.first_angle + np.arange(len(scan.ranges)) * scan.angle_step
        x = eye.x + scan.ranges * np.cos(angles) - middle.x
        y = eye.y + scan.ranges * np.sin(angles) - middle.y
        cos, sin = math.cos(middle.yaw), math.sin(middle.yaw)
        along, across = np.abs(cos * x + sin * y), np.abs(cos * y - sin * x)
        if ((along < box["length"] / 2 + 0.05) & (across < box["width"] / 2 - 0.05)).sum() >= 5:
            return round(scan.time - zero, 2)
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pair", type=Path)
    parser.add_argument("output", type=Path)
    arguments = parser.parse_args()
    pair = arguments.pair
    original = json.loads((pair / "original" / "truth.json").read_text())
    rebuilt = json.loads((pair / "rebuilt" / "rebuilt.json").read_text())
    data = {
        "original": drive(pair / "original_run", original),
        "rebuilt": drive(pair / "rebuilt_run", rebuilt),
        "result": json.loads((pair / "result.json").read_text()),
    }
    arguments.output.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
