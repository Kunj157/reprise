"""Write the Nav2 settings of one drawn release: settings.py RELEASES.json NUMBER NEW_FILE"""

import json
import re
import sys
from pathlib import Path

PLACES = {"robot_radius": 2, "inflation_radius": 2, "cost_scaling_factor": 2, "vx_max": 1}


def main() -> None:
    [release] = [
        one for one in json.loads(Path(sys.argv[1]).read_text()) if one["release"] == int(sys.argv[2])
    ]
    text = Path("robot/nav2.yaml").read_text()
    for name, places in PLACES.items():
        text, count = re.subn(rf"^(\s+{name}:) [\d.]+$", rf"\1 {release[name]}", text, flags=re.MULTILINE)
        if count != places:
            raise SystemExit(f"{name} is there {count} times, not {places} times.")
    Path(sys.argv[3]).write_text(text)


if __name__ == "__main__":
    main()
