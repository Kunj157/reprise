"""Compare a rebuilt drive with a fault with the original one and with the true fault: judge.py PAIR"""

import json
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


def error(true: dict[str, Any], found: dict[str, Any]) -> float | None:
    """Return how far the found fault is from the true one: seconds, or metres between the two places."""
    if true["kind"] != found["kind"]:
        return None
    if true["kind"] == "late scan":
        return abs(float(true["delay"]) - float(found["delay"]))
    return Pose(**true["offset"]).distance(Pose(**found["offset"]))


def main() -> None:
    pair = Path(sys.argv[1])
    original, rebuilt = end(pair / "original_run"), end(pair / "rebuilt_run")
    truth = json.loads((pair / "original" / "truth.json").read_text())
    found = json.loads((pair / "rebuilt" / "rebuilt.json").read_text())
    faults = found["faults"]
    result = {
        "true_fault": truth["faults"][0],
        "found_faults": faults,
        "error": error(truth["faults"][0], faults[0]) if len(faults) == 1 else None,
        "boxes": len(found["obstacles"]),
        "original": original and asdict(original),
        "rebuilt": rebuilt and asdict(rebuilt),
        "same": bool(original and rebuilt and original.same_as(rebuilt)),
    }
    (pair / "result.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
