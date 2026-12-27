"""Say what kind of failure a recording shows, and why. Each rule names the facts that it used."""

import hashlib
import math
from dataclasses import dataclass
from enum import StrEnum

from reprise.drive import Box, Jump
from reprise.faults import jumps, late_scan
from reprise.geometry import Pose
from reprise.rebuild import obstacles
from reprise.recording import Grid, Recording
from reprise.signature import SUCCEEDED, end_of

ON_THE_WAY = 1.0  # metres between a box and the straight line from the robot to its goal


class Kind(StrEnum):
    NONE = "no failure"
    LATE_SENSOR = "late sensor"
    JUMP = "localization jump"
    BLOCKED = "blocked way"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Finding:
    kind: Kind
    reason: str
    place: Pose | None = None
    """Where on the map it happened: the failure, or the start of the fault."""


def examine(recording: Recording) -> Finding:
    """Check the data of the robot first. If they are wrong, they also explain a way that looks blocked."""
    end = end_of(recording)
    if end.result == SUCCEEDED:
        return Finding(Kind.NONE, "The robot reached its goal.")
    if end.result != "aborted":
        return Finding(Kind.UNKNOWN, f"The goal ended as {end.result}, so the robot did not give up itself.")
    failed_at = next(
        (change.time for change in recording.steps if change.state == "FAILURE"), recording.result_time
    )
    found = [one for one in (*jumps(recording), *late_scan(recording)) if one.time <= (failed_at or math.inf)]
    if found:
        # The first fault can cause the later ones.
        first = min(found, key=lambda one: one.time)
        place = recording.robot_at(first.time - 0.1)
        if isinstance(first.fault, Jump):
            metres, degrees = math.hypot(first.fault.offset.x, first.fault.offset.y), first.fault.offset.yaw
            return Finding(
                Kind.JUMP,
                f"The position of the robot jumped by {metres:.1f} m and {abs(math.degrees(degrees)):.0f} "
                "degrees before the first failed step.",
                place,
            )
        return Finding(
            Kind.LATE_SENSOR,
            f"The laser scans came {first.fault.delay:.1f} s late, already before the first failed step.",
            place,
        )
    if end.failed_step == "path search" and end.place and recording.goal and recording.grid:
        boxes = [
            one.box
            for one in obstacles(recording, recording.grid)
            if _from_line(one.box.pose, end.place, recording.goal) <= ON_THE_WAY
        ]
        if boxes:
            nearest = min(boxes, key=lambda box: box.pose.distance(end.place or box.pose))
            return Finding(
                Kind.BLOCKED, f"There is no path, and {_words(nearest)} is not on the map.", end.place
            )
    step = end.failed_step or "no step of the behaviour tree"
    return Finding(Kind.UNKNOWN, f"First failure: {step}. No rule explains it.", end.place)


def name_of(grid: Grid) -> str:
    """Return a short name for a map. Places are comparable only on the same map."""
    head = f"{grid.cells.shape} {grid.resolution:.4f} {grid.x:.3f} {grid.y:.3f}"
    return hashlib.sha256(head.encode() + grid.cells.tobytes()).hexdigest()[:12]


def _words(box: Box) -> str:
    small, large = sorted((box.length, box.width))
    return f"a box of {small:.1f} m x {large:.1f} m at ({box.pose.x:.1f}, {box.pose.y:.1f})"


def _from_line(point: Pose, start: Pose, end: Pose) -> float:
    x, y = end.x - start.x, end.y - start.y
    length = x * x + y * y
    along = ((point.x - start.x) * x + (point.y - start.y) * y) / length if length else 0.0
    along = min(max(along, 0.0), 1.0)
    return point.distance(Pose(start.x + along * x, start.y + along * y))
