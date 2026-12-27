"""Compare the file of the recorder with the full recording of the same drive.

Usage: compare.py OUT   Reads OUT/rosbag2_* and OUT-failures/drive_*.
"""

import sys
from pathlib import Path

from reprise.rebuild import rebuild
from reprise.recording import read
from reprise.signature import end_of

SAME_PLACE = 0.05  # metres
SAME_GOAL = 0.10  # metres; the path can end a little beside the goal
SAME_TIME = 0.25  # seconds


def main() -> int:
    out = Path(sys.argv[1])
    [whole] = out.glob("rosbag2_*")
    saved = sorted(Path(f"{out}-failures").glob("drive_*"))
    full = read(whole)
    end = end_of(full)
    if end.reached_goal:
        print(f"The robot reached its goal. Files of the recorder: {len(saved)}, expected 0.")
        return 1 if saved else 0
    if len(saved) != 1:
        print(f"The goal failed. Files of the recorder: {len(saved)}, expected 1.")
        return 1
    own = read(saved[0])
    own_end = end_of(own)
    assert full.goal and full.goal_time and full.result_time and end.place
    if not (own.goal and own.goal_time and own.result_time and own_end.place):
        print("The file of the recorder has no goal or no failed step.")
        return 1
    checks = [
        ("result", 0.0 if own_end.result == end.result else 1.0, 0.0),
        ("failed step", 0.0 if own_end.failed_step == end.failed_step else 1.0, 0.0),
        ("place of the failure, m", own_end.place.distance(end.place), SAME_PLACE),
        ("goal, m", own.goal.distance(full.goal), SAME_GOAL),
        ("start time, s", abs(own.goal_time - full.goal_time), SAME_TIME),
        ("end time, s", abs(own.result_time - full.result_time), SAME_TIME),
        ("Nav2 settings", 0.0 if (saved[0] / "nav2.yaml").exists() else 1.0, 0.0),
    ]
    boxes, own_boxes = (rebuild(recording).obstacles for recording in (full, own))
    checks.append(("number of boxes", float(abs(len(boxes) - len(own_boxes))), 0.0))
    for box, own_box in zip(boxes, own_boxes, strict=False):
        checks.append(("place of the box, m", own_box.box.pose.distance(box.box.pose), SAME_PLACE))
        checks.append(("width of the box, m", abs(own_box.box.width - box.box.width), SAME_PLACE))
    sizes = [sum(file.stat().st_size for file in folder.glob("*.mcap")) / 1e6 for folder in (whole, saved[0])]
    print(f"Full recording {sizes[0]:.1f} MB, file of the recorder {sizes[1]:.1f} MB\n")
    print("| Check | Difference | Limit | |\n|---|---|---|---|")
    for name, difference, limit in checks:
        print(f"| {name} | {difference:.3f} | {limit} | {'pass' if difference <= limit else 'FAIL'} |")
    return 0 if all(difference <= limit for _, difference, limit in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
