"""Drives with wrong data of the robot, in the world of the first proof. The rebuild must never see this file.

original.py NEW_FOLDER PLACE late SECONDS        or        original.py NEW_FOLDER PLACE jump X Y DEGREES
PLACE is the x of the robot when the fault begins.
"""

import json
import math
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

from reprise.drive import Drive, Fault, Jump, LateScan, write
from reprise.geometry import Pose

BLOCKED_DOOR = Path(__file__).parent.parent / "blocked_door"
sys.path.insert(0, str(BLOCKED_DOOR))
from original import GOAL, START, walls  # noqa: E402


def main() -> None:
    folder, place, kind = Path(sys.argv[1]), Pose(float(sys.argv[2]), 0.0), sys.argv[3]
    values = [float(value) for value in sys.argv[4:]]
    fault: Fault
    if kind == "late":
        [delay] = values
        fault = LateScan(delay, place)
    elif kind == "jump":
        x, y, degrees = values
        fault = Jump(Pose(x, y, math.radians(degrees)), place)
    else:
        raise SystemExit(__doc__)
    drive = Drive(walls(), START, GOAL, [], [fault])
    write(drive, folder)
    (folder / "truth.json").write_text(json.dumps(asdict(drive), indent=1))
    for name in ("map.yaml", "map.pgm", "nav2.yaml"):
        shutil.copy(BLOCKED_DOOR / name, folder / name)


if __name__ == "__main__":
    main()
