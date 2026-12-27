"""Cut a failed drive to a smaller one that still fails in the same way."""

from collections.abc import Callable
from dataclasses import dataclass, replace

from reprise.drive import Box, Drive, Obstacle
from reprise.geometry import Pose
from reprise.recording import Recording

SMALLEST_SIDE = 0.1  # metres
FINEST_CUT = 0.05  # metres
STARTS = 8  # places on the way of the robot that can become the new start
CLEAR_OF_BOX = 0.5  # metres between a new start and the middle of a box

type Test = Callable[[Drive], bool]


@dataclass(frozen=True)
class Step:
    """One try. `kept` says if the smaller drive still failed in the same way."""

    what: str
    kept: bool


def route_to_failure(recording: Recording) -> list[Pose]:
    """Return places on the way from the start to the first failed step, the last one first."""
    failure = next((change.time for change in recording.steps if change.state == "FAILURE"), None)
    if recording.goal_time is None or failure is None:
        return []
    part = (failure - recording.goal_time) / STARTS
    places = [recording.robot_at(recording.goal_time + part * number) for number in range(STARTS, 0, -1)]
    return [place for place in places if place]


def minimize(drive: Drive, route: list[Pose], still_fails: Test) -> tuple[Drive, list[Step]]:
    """Try one cut after the other, and keep each cut after which the drive still fails."""
    steps: list[Step] = []

    def attempt(what: str, smaller: Drive) -> bool:
        nonlocal drive
        kept = still_fails(smaller)
        steps.append(Step(what, kept))
        if kept:
            drive = smaller
        return kept

    for obstacle in drive.obstacles:
        rest = [other for other in drive.obstacles if other is not obstacle]
        attempt("leave out a box", replace(drive, obstacles=rest))
    for number, obstacle in enumerate(drive.obstacles):
        if obstacle.appears_at:
            attempt("put the box there from the start", _swap(drive, number, Obstacle(obstacle.box, None)))
    if all(obstacle.appears_at is None for obstacle in drive.obstacles):
        for place in route:
            if any(place.distance(obstacle.box.pose) < CLEAR_OF_BOX for obstacle in drive.obstacles):
                continue
            if attempt(f"start at ({place.x:.2f}, {place.y:.2f})", replace(drive, start=place)):
                break
    for number in range(len(drive.obstacles)):
        for side in ("length", "width"):
            for end in (-1, 1):
                cut = getattr(drive.obstacles[number].box, side) / 2
                while cut >= FINEST_CUT:
                    old = drive.obstacles[number]
                    if getattr(old.box, side) - cut >= SMALLEST_SIDE:
                        new = replace(old, box=shorter(old.box, side, end, cut))
                        attempt(f"cut {cut:.2f} m from the {side} of a box", _swap(drive, number, new))
                    cut /= 2
    return drive, steps


def shorter(box: Box, side: str, end: int, cut: float) -> Box:
    """Move one end of the box towards its middle. The other end stays."""
    move = -end * cut / 2
    step = Pose(move, 0.0) if side == "length" else Pose(0.0, move)
    return replace(box, pose=box.pose.then(step), **{side: getattr(box, side) - cut})


def _swap(drive: Drive, number: int, obstacle: Obstacle) -> Drive:
    obstacles = [*drive.obstacles]
    obstacles[number] = obstacle
    return replace(drive, obstacles=obstacles)
