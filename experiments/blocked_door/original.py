"""The original worlds of the first proof. The rebuild must never see this file."""

import argparse
import json
import shutil
from dataclasses import asdict
from pathlib import Path

from reprise.drive import Box, Drive, Obstacle, write
from reprise.geometry import Pose

HERE = Path(__file__).parent

# Room A and room B with one door between them. The origin is where the robot started its mapping drive.
WEST, WALL, EAST = -1.0, 3.0, 7.0
SOUTH, NORTH = -2.0, 2.0
DOOR = (-0.4, 0.8)
THICK = 0.15

START = Pose(0.0, 0.0)
GOAL = Pose(6.0, 0.0)

# Metres that stay free in the door.
GAPS = {"closed": 0.0, "narrow": 0.45, "wide": 0.65}
CASES = (*GAPS, "clear")


def _between(x0: float, y0: float, x1: float, y1: float) -> Box:
    return Box(Pose((x0 + x1) / 2, (y0 + y1) / 2), x1 - x0, y1 - y0)


def walls() -> list[Box]:
    return [
        _between(WEST - THICK, SOUTH - THICK, EAST + THICK, SOUTH),
        _between(WEST - THICK, NORTH, EAST + THICK, NORTH + THICK),
        _between(WEST - THICK, SOUTH, WEST, NORTH),
        _between(EAST, SOUTH, EAST + THICK, NORTH),
        _between(WALL, SOUTH, WALL + THICK, DOOR[0]),
        _between(WALL, DOOR[1], WALL + THICK, NORTH),
        # Furniture, so that the robot can tell the two rooms and their corners apart.
        _between(0.6, SOUTH, 1.6, SOUTH + 0.4),
        _between(4.6, NORTH - 0.5, 5.2, NORTH),
    ]


def box(gap: float, side: str, shift: float) -> Box:
    """Return a box that touches one side of the door and leaves the gap on the other side."""
    low, high = DOOR
    if side == "south":
        high -= gap
    else:
        low += gap
    middle = WALL + THICK / 2 + shift
    return _between(middle - 0.15, low, middle + 0.15, high)


def drive(case: str, side: str, shift: float, appears_at: float) -> Drive:
    obstacles = [] if case == "clear" else [Obstacle(box(GAPS[case], side, shift), Pose(appears_at, 0.0))]
    return Drive(walls(), START, GOAL, obstacles)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--side", choices=("south", "north"), default="south")
    parser.add_argument("--shift", type=float, default=0.0, help="metres along the way through the door")
    parser.add_argument("--appears-at", type=float, default=0.8, help="x of the robot when the box appears")
    parser.add_argument(
        "--settings", type=Path, default=HERE / "nav2.yaml", help="Nav2 settings of the robot"
    )
    arguments = parser.parse_args()
    original = drive(arguments.case, arguments.side, arguments.shift, arguments.appears_at)
    write(original, arguments.folder)
    (arguments.folder / "truth.json").write_text(json.dumps(asdict(original), indent=2))
    for name in ("map.yaml", "map.pgm"):
        shutil.copy(HERE / name, arguments.folder / name)
    shutil.copy(arguments.settings, arguments.folder / "nav2.yaml")


if __name__ == "__main__":
    main()
