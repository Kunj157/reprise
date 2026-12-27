"""Draw ten new positions of the box for a proof run. Usage: draw_positions.py SEED

The ranges are the same for each run. Positions that a run used before are development data.
"""

import json
import random
import sys


def main() -> None:
    draw = random.Random(int(sys.argv[1]))
    positions = [
        {
            "run": run,
            "side": "north" if run % 2 else "south",
            "shift": round(draw.uniform(-0.07, 0.07), 3),
            "appears_at": round(draw.uniform(0.6, 1.1), 3),
        }
        for run in range(1, 11)
    ]
    lines = ",\n".join(f"  {json.dumps(position)}" for position in positions)
    print(f"[\n{lines}\n]")


if __name__ == "__main__":
    main()
