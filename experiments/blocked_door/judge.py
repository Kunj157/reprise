"""Compare a rebuilt drive with the original one and with the true positions."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from reprise.geometry import Pose
from reprise.recording import RecordingError, read
from reprise.signature import DriveEnd, end_of

EXPECTED = {"closed": False, "narrow": False, "wide": True, "clear": True}


def end(run: Path) -> DriveEnd | None:
    """Return how the drive ended, or nothing if the simulation itself failed."""
    measurement = json.loads((run / "measurement.json").read_text())
    if measurement["exit_code"] != 0:
        return None
    [bag] = run.glob("rosbag2_*")
    try:
        return end_of(read(bag))
    except RecordingError:
        return None


def sides(obstacle: dict[str, Any]) -> tuple[float, float, float]:
    """Return the front (the lowest x) and the two ends (y) of a box."""
    box = obstacle["box"]
    pose = Pose(**box["pose"])
    corners = [pose.then(Pose(x * box["length"] / 2, y * box["width"] / 2)) for x in (-1, 1) for y in (-1, 1)]
    ys = [corner.y for corner in corners]
    return min(corner.x for corner in corners), min(ys), max(ys)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=EXPECTED)
    parser.add_argument("pair", type=Path, help="folder with the runs of one original drive")
    parser.add_argument("--commit", required=True, help="version of this repository")
    parser.add_argument("--image", required=True, help="identity of the simulation image")
    arguments = parser.parse_args()
    pair, case = arguments.pair, arguments.case

    original = end(pair / "original_run")
    rebuilt = end(pair / "rebuilt_run")
    truth = json.loads((pair / "original" / "truth.json").read_text())["obstacles"]
    found = json.loads((pair / "rebuilt" / "rebuilt.json").read_text())["obstacles"]
    as_expected = bool(original and original.reached_goal == EXPECTED[case])
    # A pair counts for the rebuild only if its original drive ended as expected.
    # A free way must also stay free: a box that does not exist is an error, even if the robot gets past it.
    repeated = bool(as_expected and original and rebuilt and original.same_as(rebuilt))
    result: dict[str, Any] = {
        "case": case,
        "commit": arguments.commit,
        "image": arguments.image,
        "original": original and asdict(original),
        "rebuilt": rebuilt and asdict(rebuilt),
        "obstacles": len(found),
        "original_as_expected": as_expected,
        "rebuilt_as_wanted": repeated and len(found) == len(truth),
    }
    if truth:
        # No box or more than one box means that the position check fails too.
        result["face_error"] = result["width_error"] = None
    if truth and len(found) == 1:
        front, low, high = sides(truth[0])
        found_front, found_low, found_high = sides(found[0])
        result["face_error"] = round(abs(found_front - front), 3)
        result["width_error"] = round(abs((found_high - found_low) - (high - low)), 3)
    if (pair / "cleared_run").exists():
        cleared = end(pair / "cleared_run")
        result["cleared_reached_goal"] = bool(cleared and cleared.reached_goal)
    (pair / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
