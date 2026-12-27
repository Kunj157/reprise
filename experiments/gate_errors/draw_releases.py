"""Draw releases of the robot with other Nav2 settings: draw_releases.py SEED COUNT

Nobody says which release is good. Only its drives show that.
"""

import json
import random
import sys

RANGES = {
    "robot_radius": (0.20, 0.32, 3),
    "inflation_radius": (0.45, 0.90, 2),
    "cost_scaling_factor": (2.0, 6.0, 1),
    "vx_max": (0.30, 0.50, 2),
}


def main() -> None:
    draw = random.Random(int(sys.argv[1]))
    releases = [
        {"release": number}
        | {name: round(draw.uniform(low, high), digits) for name, (low, high, digits) in RANGES.items()}
        for number in range(1, int(sys.argv[2]) + 1)
    ]
    print("[\n" + ",\n".join(f"  {json.dumps(release)}" for release in releases) + "\n]")


if __name__ == "__main__":
    main()
