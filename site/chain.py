"""Make the example of the page and the film from the artifact "chain" of the workflow "Whole chain".

Run: uv run python site/chain.py FOLDER_OF_THE_ARTIFACT
One wrong setting goes all the way: the recorder saves the failed drive, Reprise rebuilds and cuts it.
Then the gate lets the good release pass and blocks the faulty one.
"""

import json
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

from export import drive

from reprise.rebuild import rebuild
from reprise.recording import read

SITE = Path(__file__).parent


def main() -> None:
    folder = Path(sys.argv[1])
    truth = json.loads((folder / "original" / "truth.json").read_text())
    [saved] = (folder / "drive-failures").glob("drive_*")
    world = asdict(rebuild(read(saved)))
    small = json.loads((folder / "scenarios" / "field" / "drive.json").read_text())
    with tempfile.TemporaryDirectory() as place:
        run = Path(place)
        (run / "rosbag2_saved").symlink_to(saved.resolve())  # drive() looks for this name
        original = drive(run, truth)
    data: dict[str, Any] = {
        "original": original,
        "rebuilt": drive(folder / "minimize" / "000" / "run", world),
    }
    for release in ("good", "faulty"):
        data[release] = [
            drive(folder / release / "field" / f"{number:03}" / "run", small) for number in range(3)
        ]
        for one in data[release]:
            one["box_seen"] = None  # the box is there from the start
            data["walls"] = one.pop("walls")
    data["cuts"] = json.loads((folder / "scenarios" / "field" / "origin.json").read_text())["steps"]
    (SITE / "data" / "chain.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
    for name in ("original", "rebuilt"):
        one = data[name]
        print(
            name,
            one["result"],
            one["seconds"],
            one["failure"],
            one["box"],
            one["box_seen"],
            len(one["walls"]),
        )


if __name__ == "__main__":
    main()
