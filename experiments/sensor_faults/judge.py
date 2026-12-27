"""Compare a rebuilt drive with the original one, and the found fault with the true one: judge.py PAIR"""

import json
import math
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

from reprise.geometry import Pose
from reprise.recording import RecordingError, read
from reprise.signature import DriveEnd, end_of


def end(run: Path) -> DriveEnd | None:
    """Return how the drive ended, or nothing if the simulation itself failed."""
    measurement = run / "measurement.json"
    if not measurement.exists() or json.loads(measurement.read_text())["exit_code"] != 0:
        return None
    [bag] = run.glob("rosbag2_*")
    try:
        return end_of(read(bag))
    except RecordingError:
        return None


def error(true: dict[str, Any], found: dict[str, Any]) -> dict[str, float]:
    """Return how far the found fault is from the true one. Nothing: it is another kind of fault."""
    if true["kind"] != found["kind"]:
        return {}
    start = Pose(0.0, 0.0) if found["at"] is None else Pose(**found["at"])
    errors = {"start": start.distance(Pose(**true["at"]))}
    if true["kind"] == "late scan":
        return errors | {"delay": abs(float(true["delay"]) - float(found["delay"]))}
    one, other = Pose(**true["offset"]), Pose(**found["offset"])
    return errors | {"way": one.distance(other), "turn": abs(math.remainder(one.yaw - other.yaw, math.tau))}


def main() -> None:
    pair = Path(sys.argv[1])
    original, rebuilt = end(pair / "original_run"), end(pair / "rebuilt_run")
    true = json.loads((pair / "original" / "truth.json").read_text())["faults"]
    drive = json.loads((pair / "rebuilt" / "rebuilt.json").read_text())
    found = drive["faults"]
    result = {
        "true_faults": true,
        "found_faults": found,
        "errors": error(true[0], found[0]) if len(true) == len(found) == 1 else {},
        "boxes": len(drive["obstacles"]),
        "original": original and asdict(original),
        "rebuilt": rebuilt and asdict(rebuilt),
        "same": bool(original and rebuilt and original.same_as(rebuilt)),
    }
    (pair / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
