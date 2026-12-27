"""Draw new cases for a proof run. Usage: draw_cases.py SEED RUNS

The ranges are the same for each run. Cases that a run used before are development data.
"""

import json
import random
import sys
from typing import Any

NEAR = 0.3  # metres; the fault begins when the robot is this near to its place


def main() -> None:
    draw = random.Random(int(sys.argv[1]))

    def between(low: float, high: float) -> float:
        return round(draw.uniform(low, high), 2)

    cases: list[dict[str, Any]] = []
    for run in range(1, int(sys.argv[2]) + 1):
        side = 1 if run % 2 else -1
        starts = {case: between(0.8, 1.6) for case in ("late", "slow", "shift", "turn")}
        # The robot then believes that it stands on free floor near the south wall, far from its path.
        back = round(between(-0.5, 0.2) - (starts["shift"] - NEAR), 2)
        faults = {
            "late": {"kind": "late scan", "delay": between(1.0, 2.0)},
            "slow": {"kind": "late scan", "delay": between(0.4, 0.5)},
            "shift": {
                "kind": "jump",
                "offset": {"x": back, "y": -between(1.66, 1.74), "yaw": 0.0},
            },
            "turn": {"kind": "jump", "offset": {"x": 0.0, "y": 0.0, "yaw": side * between(1.2, 1.9)}},
        }
        for case, fault in faults.items():
            at = {"x": starts[case], "y": 0.0, "yaw": 0.0}
            cases.append({"name": f"{case}-{run}", "faults": [fault | {"at": at}]})
        cases.append({"name": f"clear-{run}", "faults": []})
    print("[\n" + ",\n".join(f"  {json.dumps(case)}" for case in cases) + "\n]")


if __name__ == "__main__":
    main()
