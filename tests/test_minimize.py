from dataclasses import replace

import pytest

from reprise.drive import Box, Drive, Jump, LateScan, Obstacle
from reprise.geometry import Pose
from reprise.minimize import minimize, shorter

DOOR = (-0.4, 0.8)
IN_DOOR = Box(Pose(3.0, 0.0), 0.3, 0.8)
ASIDE = Box(Pose(1.0, 1.5), 0.3, 0.3)
ROUTE = [Pose(1.2, 0.0), Pose(0.8, 0.0), Pose(0.4, 0.0)]


def blocked(drive: Drive, robot: float = 0.65) -> bool:
    """A robot of this width finds no gap beside the boxes in the door."""
    free = [DOOR]
    for obstacle in drive.obstacles:
        box = obstacle.box
        if abs(box.pose.x - 3.0) > 0.2:
            continue
        low, high = box.pose.y - box.width / 2, box.pose.y + box.width / 2
        free = [part for a, b in free for part in ((a, min(b, low)), (max(a, high), b))]
    return all(b - a < robot for a, b in free)


WHOLE = Drive(
    [IN_DOOR], Pose(0.0, 0.0), Pose(6.0, 0.0), [Obstacle(IN_DOOR, Pose(0.8, 0.0)), Obstacle(ASIDE, None)]
)


def test_keeps_only_what_the_failure_needs() -> None:
    small, steps = minimize(WHOLE, ROUTE, blocked)
    [obstacle] = small.obstacles
    assert obstacle.appears_at is None
    assert small.start == ROUTE[0]
    assert obstacle.box.width < 0.3
    assert blocked(small)
    assert any(not step.kept for step in steps)


def test_changes_nothing_when_each_cut_removes_the_failure() -> None:
    small, steps = minimize(WHOLE, ROUTE, lambda drive: drive == WHOLE)
    assert small == WHOLE
    assert not any(step.kept for step in steps)


def test_a_box_that_must_appear_keeps_the_start() -> None:
    def needs_the_surprise(drive: Drive) -> bool:
        return any(obstacle.appears_at for obstacle in drive.obstacles)

    small, _ = minimize(WHOLE, ROUTE, needs_the_surprise)
    assert small.start == WHOLE.start


@pytest.mark.parametrize("end", [-1, 1])
def test_a_cut_moves_only_one_end(end: int) -> None:
    box = replace(IN_DOOR, pose=Pose(3.0, 0.1))
    cut = shorter(box, "width", end, 0.2)
    kept, moved = box.pose.y - end * 0.4, box.pose.y + end * 0.4
    assert cut.pose.y - end * cut.width / 2 == pytest.approx(kept)
    assert cut.pose.y + end * cut.width / 2 == pytest.approx(moved - end * 0.2)


def test_a_delay_shrinks_to_what_the_failure_needs() -> None:
    late = LateScan(2.0, Pose(1.0, 0.0))
    whole = replace(WHOLE, obstacles=[], faults=[late, Jump(Pose(1.0, 0.0), Pose(2.0, 0.0))])

    def too_late(drive: Drive) -> bool:
        return any(isinstance(fault, LateScan) and fault.delay > 0.8 for fault in drive.faults)

    small, _ = minimize(whole, ROUTE, too_late)
    [fault] = small.faults
    assert isinstance(fault, LateScan)
    assert 0.8 < fault.delay <= 0.95
    assert fault.at is None
    assert small.start == ROUTE[0]


def test_a_jump_loses_its_turn_and_gets_shorter() -> None:
    whole = replace(WHOLE, obstacles=[], faults=[Jump(Pose(2.0, 1.0, 1.0), Pose(1.0, 0.0))])

    def far_to_the_left(drive: Drive) -> bool:
        return any(isinstance(fault, Jump) and fault.at and fault.offset.y > 0.6 for fault in drive.faults)

    small, _ = minimize(whole, ROUTE, far_to_the_left)
    [fault] = small.faults
    assert isinstance(fault, Jump)
    assert fault.at is not None
    assert fault.offset.yaw == 0.0
    assert 0.6 < fault.offset.y <= 0.7
    assert small.start == WHOLE.start
