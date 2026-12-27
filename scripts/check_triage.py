"""Compare the triage with the known cause of real recordings: check_triage.py FOLDER

FOLDER has one file KIND-NUMBER.mcap or one folder KIND-NUMBER/original_run for each drive.
"""

import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from reprise.recording import read
from reprise.triage import Kind, examine

CAUSES = {
    "closed": Kind.BLOCKED,
    "narrow": Kind.BLOCKED,
    "late": Kind.LATE_SENSOR,
    "shift": Kind.JUMP,
    "turn": Kind.JUMP,
    # The robot reaches its goal in spite of a box, slow scans or nothing at all.
    "wide": Kind.NONE,
    "slow": Kind.NONE,
    "clear": Kind.NONE,
}


def look(file: Path) -> tuple[str, Kind, bool, str]:
    name = file.parents[2].name if file.parent.name.startswith("rosbag2_") else file.stem
    recording = read(file)
    finding = examine(recording)
    cause = CAUSES[name.rsplit("-", 1)[0]]
    # A drive can also end in another way than planned. A drive that reached its goal has no failure.
    truth = Kind.NONE if recording.result == "succeeded" else cause
    return name, truth, finding.kind is truth, f"{finding.kind}: {finding.reason}"


def main() -> int:
    folder = Path(sys.argv[1])
    files = [*folder.glob("*.mcap"), *folder.rglob("original_run/rosbag2_*/*.mcap")]
    if not files:
        print("No recordings.")
        return 1
    good, total = Counter[str](), Counter[str]()
    with ProcessPoolExecutor(4) as workers:
        for name, truth, correct, text in workers.map(look, sorted(files)):
            total[truth] += 1
            good[truth] += correct
            if not correct:
                print(f"WRONG {name}: the cause is {truth}, but the triage says {text}")
    for kind in total:
        print(f"{kind}: {good[kind]} of {total[kind]} correct")
    return 0 if good == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
