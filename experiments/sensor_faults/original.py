"""Drives with wrong data of the robot, in the world of the first proof. The rebuild must never see this file.

original.py CASES.json NAME NEW_FOLDER
"""

import json
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

from reprise.drive import load, write

BLOCKED_DOOR = Path(__file__).parent.parent / "blocked_door"
sys.path.insert(0, str(BLOCKED_DOOR))
from original import GOAL, START, walls  # noqa: E402


def main() -> None:
    cases, name, folder = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    [case] = [one for one in json.loads(cases.read_text()) if one["name"] == name]
    folder.mkdir(parents=True)
    truth = {
        "walls": [asdict(wall) for wall in walls()],
        "start": asdict(START),
        "goal": asdict(GOAL),
        "obstacles": [],
        "faults": case["faults"],
    }
    (folder / "truth.json").write_text(json.dumps(truth, indent=1))
    write(load(folder / "truth.json"), folder)
    for file in ("map.yaml", "map.pgm", "nav2.yaml"):
        shutil.copy(BLOCKED_DOOR / file, folder / file)


if __name__ == "__main__":
    main()
