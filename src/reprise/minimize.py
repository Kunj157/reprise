"""Cut a failed drive to a smaller one that still fails in the same way."""

from collections.abc import Callable
from dataclasses import dataclass, replace

from reprise.drive import Box, Drive, Fault, Jump, LateScan, Obstacle
from reprise.faults import jumps, late_scan
from reprise.geometry import Pose
from reprise.recording import Recording
from reprise.signature import STEPS

SMALLEST_SIDE = 0.1  # metres
FINEST_CUT = 0.05  # metres
FINEST_DELAY = 0.1  # seconds
FINEST_OFFSET = 0.1  # metres
STARTS = 8  # places on the way of the robot that can become the new start
CLEAR_OF_BOX = 0.5  # metres between a new start and the middle of a box

type Test = Callable[[Drive], bool]


@dataclass(frozen=True)
class Step:
    """One try. `kept` says if the smaller drive still failed in the same way."""

    what: str
    kept: bool


def route_to_failure(recording: Recording) -> list[Pose]:
    """Return places on the way from the start to the failure, the last one first.

    After a fault, the robot does not know its place. So the way ends at the first fault.
    """
    failed = [one.time for one in recording.steps if one.state == "FAILURE" and one.step in STEPS]
    ends = [*failed[:1], *(found.time for found in (*jumps(recording), *late_scan(recording)))]
    failure = min(ends, default=None)
    if recording.goal_time is None or failure is None or failure <= recording.goal_time:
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
    for fault in drive.faults:
        others = [other for other in drive.faults if other is not fault]
        attempt(f"leave out a fault: {fault.kind}", replace(drive, faults=others))
    for number, obstacle in enumerate(drive.obstacles):
        if obstacle.appears_at:
            attempt("put the box there from the start", _swap(drive, number, Obstacle(obstacle.box, None)))
    for number, fault in enumerate(drive.faults):
        if fault.at:
            attempt(f"{fault.kind} from the start", _swap_fault(drive, number, replace(fault, at=None)))
    if all(one.appears_at is None for one in drive.obstacles) and not any(one.at for one in drive.faults):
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
    for number in range(len(drive.faults)):
        for what, smaller in _weaker(drive.faults[number]):
            if attempt(what, _swap_fault(drive, number, smaller)):
                break

        def weaker(what: str, fault: Fault, number: int = number) -> bool:
            return attempt(what, _swap_fault(drive, number, fault))

        _shrink(drive.faults[number], weaker)
    return drive, steps


def _weaker(fault: Fault) -> list[tuple[str, Fault]]:
    """A jump has two parts. Often one of them is enough."""
    if isinstance(fault, LateScan):
        return []
    offset = fault.offset
    return [
        ("jump without the turn", replace(fault, offset=Pose(offset.x, offset.y, 0.0))),
        ("jump without the way", replace(fault, offset=Pose(0.0, 0.0, offset.yaw))),
    ]


def _shrink(fault: Fault, attempt: Callable[[str, Fault], bool]) -> None:
    """Make the fault smaller in ever finer cuts, down to the finest one."""
    if isinstance(fault, LateScan):
        cut = fault.delay / 2
        while cut >= FINEST_DELAY:
            smaller = replace(fault, delay=fault.delay - cut)
            if attempt(f"scans only {smaller.delay:.2f} s late", smaller):
                fault = smaller
            cut /= 2
        return
    whole, share, cut = fault.offset, 1.0, 0.5
    size = max(Pose(0.0, 0.0).distance(whole), abs(whole.yaw))
    while cut * size >= FINEST_OFFSET:
        less = share - cut
        offset = Pose(whole.x * less, whole.y * less, whole.yaw * less)
        if attempt(f"jump with {less:.0%} of its size", Jump(offset, fault.at)):
            share = less
        cut /= 2


def _swap_fault(drive: Drive, number: int, fault: Fault) -> Drive:
    faults = [*drive.faults]
    faults[number] = fault
    return replace(drive, faults=faults)


def shorter(box: Box, side: str, end: int, cut: float) -> Box:
    """Move one end of the box towards its middle. The other end stays."""
    move = -end * cut / 2
    step = Pose(move, 0.0) if side == "length" else Pose(0.0, move)
    return replace(box, pose=box.pose.then(step), **{side: getattr(box, side) - cut})


def _swap(drive: Drive, number: int, obstacle: Obstacle) -> Drive:
    obstacles = [*drive.obstacles]
    obstacles[number] = obstacle
    return replace(drive, obstacles=obstacles)
