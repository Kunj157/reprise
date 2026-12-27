"""Rebuild worlds from drives with a computed laser scanner. Gazebo is not necessary."""

import math

import numpy as np
import pytest

from reprise.drive import NEAR, SPAWN_TIME, Box
from reprise.geometry import Pose
from reprise.rebuild import rebuild, walls
from reprise.recording import Grid, Recording, RecordingError, Scan, Track

RESOLUTION = 0.05
ANGLES = np.radians(np.arange(360))


def block(x0: float, y0: float, x1: float, y1: float) -> Box:
    return Box(Pose((x0 + x1) / 2, (y0 + y1) / 2), x1 - x0, y1 - y0)


# Two rooms and a door from y = -0.4 to y = 0.8 at x = 3.
ROOMS = [
    block(-1.2, -2.2, 7.2, -2.0),
    block(-1.2, 2.0, 7.2, 2.2),
    block(-1.2, -2.0, -1.0, 2.0),
    block(7.0, -2.0, 7.2, 2.0),
    block(3.0, -2.0, 3.15, -0.4),
    block(3.0, 0.8, 3.15, 2.0),
]


def laser(eye: Pose, boxes: list[Box]) -> np.ndarray:
    """Return the distance to the nearest box for each angle."""
    nearest = np.full(len(ANGLES), np.inf)
    for box in boxes:
        turn = eye.yaw + ANGLES - box.pose.yaw
        way = np.column_stack((np.cos(turn), np.sin(turn)))
        cos, sin = math.cos(box.pose.yaw), math.sin(box.pose.yaw)
        dx, dy = eye.x - box.pose.x, eye.y - box.pose.y
        origin = np.array([cos * dx + sin * dy, -sin * dx + cos * dy])
        half = np.array([box.length, box.width]) / 2
        with np.errstate(divide="ignore", invalid="ignore"):
            sides = np.stack(((-half - origin) / way, (half - origin) / way))
        enter, leave = sides.min(axis=0).max(axis=1), sides.max(axis=0).min(axis=1)
        hit = (enter <= leave) & (enter > 0)
        nearest[hit] = np.minimum(nearest[hit], enter[hit])
    return nearest


def room_map() -> Grid:
    rows, columns = 100, 180
    cells = np.full((rows, columns), -1, dtype=np.int8)
    cells[10:90, 20:180] = 0
    for box in ROOMS:
        x0, x1 = box.pose.x - box.length / 2 + 2, box.pose.x + box.length / 2 + 2
        y0, y1 = box.pose.y - box.width / 2 + 2.5, box.pose.y + box.width / 2 + 2.5
        cells[
            round(y0 / RESOLUTION) : round(y1 / RESOLUTION), round(x0 / RESOLUTION) : round(x1 / RESOLUTION)
        ] = 100
    return Grid(cells, RESOLUTION, -2.0, -2.5)


def drive_past(
    box: Box | None,
    appears_at: float = 0.6,
    seed: int = 1,
    until: float = 2.0,
    lane: float = 0.0,
    speed: float = 0.25,
) -> Recording:
    """Drive from x = 0 towards the door, and change to the lane before it.

    There is a small error of the scanner and of the known position.
    """
    noise = np.random.default_rng(seed)
    recording = Recording(grid=room_map(), goal=Pose(6.0, 0.0), goal_time=0.0, robot_in_odom=Track())
    recording.odom_in_map.add(0.0, Pose(0.0, 0.0))
    recording.scanner_on_robot = Pose(-0.064, 0.0)
    for step in range(round(until / 0.05) + 1):
        time = step * 0.05 / speed
        aside = lane * min(step / 40, 1.0)
        robot = Pose(step * 0.05, aside + 0.1 * math.sin(step / 8), 0.1 * math.cos(step / 8))
        there = [box] if box and robot.x >= appears_at else []
        ranges = laser(robot.then(recording.scanner_on_robot), ROOMS + there)
        ranges = ranges + noise.normal(0, 0.01, len(ranges))
        believed = Pose(robot.x + noise.normal(0, 0.01), robot.y + noise.normal(0, 0.01), robot.yaw)
        recording.robot_in_odom.add(time, believed)
        recording.scans.append(Scan(time, time, ranges, 0.0, math.radians(1), 20.0))
    return recording


@pytest.mark.parametrize(
    ("low", "high"),
    [(-0.4, 0.8), (-0.4, 0.35), (-0.4, 0.15), (0.05, 0.8), (0.25, 0.8), (-0.1, 0.5)],
    ids=["closed", "narrow south", "wide south", "narrow north", "wide north", "middle"],
)
@pytest.mark.parametrize("shift", [-0.3, 0.0])
def test_finds_the_box_in_the_door(low: float, high: float, shift: float) -> None:
    drive = rebuild(drive_past(block(2.925 + shift, low, 3.225 + shift, high)))
    [obstacle] = drive.obstacles
    box = obstacle.box
    corners = [box.pose.then(Pose(x * box.length / 2, y * box.width / 2)) for x in (-1, 1) for y in (-1, 1)]
    assert min(corner.x for corner in corners) == pytest.approx(2.925 + shift, abs=0.05)
    assert min(corner.y for corner in corners) == pytest.approx(low, abs=0.06)
    assert max(corner.y for corner in corners) == pytest.approx(high, abs=0.06)
    assert obstacle.appears_at is not None


@pytest.mark.parametrize("speed", [0.15, 0.25, 0.5])
def test_the_box_is_visible_again_at_the_moment_when_the_robot_first_saw_it(speed: float) -> None:
    recording = drive_past(block(2.925, -0.4, 3.225, 0.8), appears_at=0.8, speed=speed)
    [obstacle] = rebuild(recording).obstacles
    place = obstacle.appears_at
    assert place is not None
    times = np.arange(0, 2.0 / speed, 0.01)
    robots = [recording.robot_in_odom.between(time) for time in times]
    starts = next(
        time for time, robot in zip(times, robots, strict=True) if robot and robot.distance(place) <= NEAR
    )
    assert starts + SPAWN_TIME == pytest.approx(0.8 / speed, abs=0.15)


@pytest.mark.parametrize(
    ("low", "high", "lane"), [(-0.4, 0.15, 0.475), (0.25, 0.8, -0.075)], ids=["south", "north"]
)
def test_finds_the_whole_box_after_the_robot_passed_it(low: float, high: float, lane: float) -> None:
    [obstacle] = rebuild(drive_past(block(2.925, low, 3.225, high), until=5.0, lane=lane)).obstacles
    box = obstacle.box
    corners = [box.pose.then(Pose(x * box.length / 2, y * box.width / 2)) for x in (-1, 1) for y in (-1, 1)]
    assert min(corner.x for corner in corners) == pytest.approx(2.925, abs=0.05)
    assert min(corner.y for corner in corners) == pytest.approx(low, abs=0.06)
    assert max(corner.y for corner in corners) == pytest.approx(high, abs=0.06)


def test_finds_a_turned_box() -> None:
    drive = rebuild(drive_past(Box(Pose(2.2, 1.0, math.radians(30)), 0.5, 0.4)))
    [obstacle] = drive.obstacles
    turn = math.remainder(obstacle.box.pose.yaw - math.radians(30), math.pi / 2)
    assert abs(turn) < math.radians(6)
    assert obstacle.box.pose.distance(Pose(2.2, 1.0)) < 0.12


@pytest.mark.parametrize("seed", range(5))
def test_a_free_way_has_no_obstacle(seed: int) -> None:
    assert rebuild(drive_past(None, seed=seed)).obstacles == []


def test_a_box_that_was_always_there_has_no_place_of_appearance() -> None:
    [obstacle] = rebuild(drive_past(block(2.925, -0.4, 3.225, 0.8), appears_at=0.0)).obstacles
    assert obstacle.appears_at is None


def test_walls_cover_exactly_the_occupied_cells() -> None:
    grid = room_map()
    boxes = walls(grid)
    again = np.zeros_like(grid.cells)
    for box in boxes:
        column = round((box.pose.x - box.length / 2 - grid.x) / RESOLUTION)
        row = round((box.pose.y - box.width / 2 - grid.y) / RESOLUTION)
        again[
            row : row + round(box.width / RESOLUTION), column : column + round(box.length / RESOLUTION)
        ] += 100
    assert ((again == 100) == (grid.cells == 100)).all()
    assert len(boxes) < 12


def test_closes_a_hole_in_a_wall_and_the_edge_of_the_map() -> None:
    cells = np.zeros((6, 6), dtype=np.int8)
    cells[:, 0] = 100
    cells[3, 0] = -1
    boxes = walls(Grid(cells, 1.0, 0.0, 0.0))
    area = sum(box.length * box.width for box in boxes)
    assert area == 6 + 7 + 7 + 6  # left wall, edge below, edge above, right edge
    assert any(
        abs(box.pose.x - 0.5) <= box.length / 2 and abs(box.pose.y - 3.5) <= box.width / 2 for box in boxes
    )


def test_a_recording_without_a_goal_is_refused() -> None:
    recording = drive_past(None)
    recording.goal = None
    with pytest.raises(RecordingError, match="goal"):
        rebuild(recording)


def test_the_drive_keeps_its_start_and_goal() -> None:
    drive = rebuild(drive_past(None))
    assert drive.start.distance(Pose(0.0, 0.0)) < 0.05
    assert drive.goal == Pose(6.0, 0.0)
