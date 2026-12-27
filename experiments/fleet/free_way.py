"""Write the scenario of a gate that knows only a free way: free_way.py NEW_FOLDER"""

import json
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

BLOCKED_DOOR = Path(__file__).parent.parent / "blocked_door"
sys.path.insert(0, str(BLOCKED_DOOR))
from original import drive  # noqa: E402

folder = Path(sys.argv[1])
folder.mkdir(parents=True)
(folder / "drive.json").write_text(json.dumps(asdict(drive("clear", "south", 0.0, 0.6)), indent=1) + "\n")
for name in ("map.yaml", "map.pgm"):
    shutil.copy(BLOCKED_DOOR / name, folder / name)
