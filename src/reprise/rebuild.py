"""Rebuild the world of a drive from its recording alone.

Walls come from the map. Obstacles come from laser points that hit a place which the map shows as free.
"""

import math
from dataclasses import dataclass, replace

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage

from reprise.drive import NEAR, SPAWN_TIME, Box, Drive, Obstacle
from reprise.faults import jumps, late_scan
from reprise.geometry import Pose
from reprise.recording import Grid, Recording, RecordingError, Scan

type Points = NDArray[np.float64]
type Mask = NDArray[np.bool_]

OCCUPIED = 65  # value of a map cell, as Nav2 reads it
FREE = 25
WALL_MARGIN = 0.15  # metres; a small position error moves wall points this far
MAX_RANGE = 4.0  # metres; far points move too much when the angle is a little wrong
MAX_TURN = 0.3  # radians per second; scans during a fast turn are not exact
FIT_STEPS = ((0.04, math.radians(1.5)), (0.02, math.radians(0.7)), (0.01, math.radians(0.3)))  # metres, turn
FIT_LIMIT = 0.2  # metres; a point farther from a wall does not belong to a wall
MIN_SCANS = 5  # a cell counts only if so many scans hit it, so people who walk past do not count
MIN_CELLS = 3
HIDDEN_DEPTH = 0.3  # metres; the scanner cannot see how deep a box is


def rebuild(recording: Recording) -> Drive:
    if recording.grid is None or recording.goal is None or recording.goal_time is None:
        raise RecordingError("The recording needs a map and a goal.")
    start = recording.robot_at(recording.goal_time)
    if start is None:
        raise RecordingError("The recording does not show where the robot started.")
    found_jumps, late = jumps(recording), late_scan(recording)
    # After a jump, the robot does not know its place. So its laser points say nothing about the world.
    until = found_jumps[0].time if found_jumps else math.inf
    before = replace(recording, scans=[scan for scan in recording.scans if scan.time < until])
    faults = [found.fault for found in sorted([*found_jumps, *late], key=lambda found: found.time)]
    return Drive(walls(recording.grid), start, recording.goal, obstacles(before, recording.grid), faults)


def _wall_cells(grid: Grid) -> Mask:
    """Return the cells with a wall, with one more cell on each side of the map.

    A map from a real scanner has holes in its walls. So each cell at the edge of the free floor is a wall
    too.
    This also closes the ways into places that the robot never saw.
    """
    cells = np.pad(grid.cells, 1, constant_values=-1)
    free = (cells >= 0) & (cells < FREE)
    return (cells >= OCCUPIED) | (_grow(free, 1) & ~free)


def walls(grid: Grid) -> list[Box]:
    """Cover the walls with as few boxes as a simple search finds."""
    left = _wall_cells(grid)
    boxes = []
    for row, column in np.argwhere(left):
        if not left[row, column]:
            continue
        end = column
        while end < left.shape[1] and left[row, end]:
            end += 1
        top = row
        while top < left.shape[0] and left[top, column:end].all():
            top += 1
        left[row:top, column:end] = False
        length, width = (end - column) * grid.resolution, (top - row) * grid.resolution
        x, y = grid.x + (column - 1) * grid.resolution, grid.y + (row - 1) * grid.resolution
        boxes.append(Box(Pose(x + length / 2, y + width / 2), length, width))
    return boxes


@dataclass(frozen=True)
class _View:
    """The points of one scan on free ground, and the place from which the robot saw them."""

    time: float
    robot: Pose
    points: Points


def obstacles(recording: Recording, grid: Grid) -> list[Obstacle]:
    open_floor = _far_from_walls(grid)
    # The map does not say where in a cell the wall is. So each point in a wall cell has the distance zero.
    to_wall = np.maximum(ndimage.distance_transform_edt(grid.cells < OCCUPIED) - 0.5, 0) * grid.resolution
    views = [view for scan in recording.scans if (view := _view(recording, scan, grid, open_floor, to_wall))]
    hits = np.zeros(grid.cells.shape, dtype=np.int64)
    for view in views:
        hits[tuple(np.unique(_cells(grid, view.points), axis=0).T)] += 1

    found = []
    for group in _groups(hits >= MIN_SCANS):
        near_group = _grow(group, 1)
        points, eyes = [], []
        for view in views:
            seen = view.points[near_group[tuple(_cells(grid, view.points).T)]]
            points.append(seen)
            eyes.append(np.tile([view.robot.x, view.robot.y], (len(seen), 1)))
        box = _box(np.concatenate(points), np.concatenate(eyes)[0], grid)
        found.append(Obstacle(box, _appears_at(recording, views, box)))
    return found


def _view(recording: Recording, scan: Scan, grid: Grid, open_floor: Mask, to_wall: Points) -> _View | None:
    odom = recording.odom_in_map.at(scan.time)
    before, robot, after = (recording.robot_in_odom.between(scan.time + step) for step in (-0.1, 0.0, 0.1))
    if odom is None or before is None or robot is None or after is None:
        return None
    if abs(math.remainder(after.yaw - before.yaw, math.tau)) / 0.2 > MAX_TURN:
        return None
    seen = np.isfinite(scan.ranges) & (scan.ranges < scan.range_max)
    angles, ranges = scan.first_angle + np.flatnonzero(seen) * scan.angle_step, scan.ranges[seen]
    scanner = recording.scanner_on_robot
    beams = np.column_stack((ranges * np.cos(angles), ranges * np.sin(angles))) @ _axes(scanner.yaw).T
    beams += (scanner.x, scanner.y)
    on_map = _fit(odom.then(robot), beams, grid, to_wall)
    points = _place(on_map, beams[ranges < MAX_RANGE])
    cells = _cells(grid, points)
    inside = (cells >= 0).all(axis=1) & (cells < grid.cells.shape).all(axis=1)
    points, cells = points[inside], cells[inside]
    return _View(scan.time, on_map, points[open_floor[tuple(cells.T)]])


def _fit(pose: Pose, beams: Points, grid: Grid, to_wall: Points) -> Pose:
    """Move the robot a little, so that its laser points lie on the walls of the map.

    The position that the robot knew during the drive can be wrong by some centimetres and degrees.
    """

    def error(guess: Pose) -> float:
        cells = (_place(guess, beams)[:, ::-1] - (grid.y, grid.x)) / grid.resolution - 0.5
        distance = ndimage.map_coordinates(to_wall, cells.T, order=1, mode="nearest")
        moved = guess.distance(pose) + abs(guess.yaw - pose.yaw)
        # Along a straight wall, all places fit. Then the smallest move wins.
        return float(np.minimum(distance, FIT_LIMIT).mean() + 0.005 * moved)

    best, least = pose, error(pose)
    for step, turn in FIT_STEPS:
        for _ in range(10):
            guesses = [
                Pose(best.x + dx, best.y + dy, best.yaw + dyaw)
                for dx, dy, dyaw in (
                    (step, 0, 0), (-step, 0, 0), (0, step, 0), (0, -step, 0), (0, 0, turn), (0, 0, -turn)
                )
            ]  # fmt: skip
            errors = [error(guess) for guess in guesses]
            if min(errors) >= least:
                break
            least = min(errors)
            best = guesses[errors.index(least)]
    return best


def _place(pose: Pose, points: Points) -> Points:
    """Move points from the frame of the robot to the frame of the map."""
    return points @ _axes(pose.yaw).T + (pose.x, pose.y)


def _far_from_walls(grid: Grid) -> Mask:
    free = (grid.cells >= 0) & (grid.cells < FREE)
    near_wall = _grow(_wall_cells(grid), round(WALL_MARGIN / grid.resolution))
    return free & ~near_wall[1:-1, 1:-1]


def _cells(grid: Grid, points: Points) -> NDArray[np.int64]:
    """Return the row and the column of each point."""
    return np.floor((points[:, ::-1] - (grid.y, grid.x)) / grid.resolution).astype(np.int64)


def _grow(mask: Mask, cells: int) -> Mask:
    """Add all cells that are at most so many cells away."""
    return ndimage.binary_dilation(mask, np.ones((3, 3)), iterations=cells) if cells else mask


def _groups(mask: Mask) -> list[Mask]:
    """Split the cells into groups. A hole of one cell does not split a group."""
    numbers, count = ndimage.label(_grow(mask, 1), np.ones((3, 3)))
    groups = [mask & (numbers == number) for number in range(1, count + 1)]
    return [group for group in groups if group.sum() >= MIN_CELLS]


def _box(points: Points, eye: Points, grid: Grid) -> Box:
    """Fit a rectangle to the visible sides, and guess the side that the robot did not see."""
    yaw = max(np.radians(np.arange(0, 90)), key=lambda angle: _closeness(points @ _axes(angle)))
    axes = _axes(yaw)
    low, high = np.percentile(points @ axes, (1, 99), axis=0)
    seen_from = eye @ axes - (low + high) / 2
    deep = int(np.argmax(np.abs(seen_from) - (high - low) / 2))
    missing = max(HIDDEN_DEPTH - (high[deep] - low[deep]), 0.0)
    if seen_from[deep] > 0:
        low[deep] -= missing
    else:
        high[deep] += missing

    # Points close to a wall were ignored. So a box that ends just before a wall goes on to the wall.
    for along in (0, 1):
        across = 1 - along
        line = np.linspace(low[across], high[across], 13)
        for ends, direction in ((low, -1), (high, 1)):
            for step in np.arange(0.0, WALL_MARGIN + 2 * grid.resolution, 0.01):
                side = np.empty((len(line), 2))
                side[:, across], side[:, along] = line, ends[along] + direction * step
                cells = np.clip(_cells(grid, side @ axes.T), 0, np.array(grid.cells.shape) - 1)
                if (grid.cells[tuple(cells.T)] >= OCCUPIED).any():
                    ends[along] += direction * step
                    break
    middle = axes @ ((low + high) / 2)
    return Box(Pose(float(middle[0]), float(middle[1]), float(yaw)), *(float(size) for size in high - low))


def _axes(yaw: float) -> Points:
    """Return the two directions of a box as columns."""
    cos, sin = math.cos(yaw), math.sin(yaw)
    return np.array([[cos, -sin], [sin, cos]])


def _closeness(points: Points) -> float:
    """Say how well the points lie on the sides of a rectangle.

    Zhang et al., "Efficient L-Shape Fitting for Vehicle Detection Using Laser Scanners", 2017.
    """
    low, high = np.percentile(points, (1, 99), axis=0)
    to_side = np.minimum(np.abs(points - low), np.abs(high - points)).min(axis=1)
    return float((1 / np.maximum(to_side, 0.01)).sum())


def _appears_at(recording: Recording, views: list[_View], box: Box) -> Pose | None:
    """Return the place that makes the box visible when the robot first saw it.

    The simulator needs time to add the box, and it starts when the robot is NEAR the place.
    Returns nothing if the box was there from the start.
    """
    first = _first_seen(views, box)
    if first is None or first is views[0]:
        return None
    time = first.time - SPAWN_TIME
    odom, robot = recording.odom_in_map.at(time), recording.robot_in_odom.between(time)
    start = odom.then(robot) if odom and robot else first.robot
    return replace(start.then(Pose(NEAR, 0.0)), yaw=0.0)


def _first_seen(views: list[_View], box: Box) -> _View | None:
    for view in views:
        on_box = (view.points - (box.pose.x, box.pose.y)) @ _axes(box.pose.yaw)
        near = np.abs(on_box) <= np.array([box.length, box.width]) / 2 + 0.05
        if near.all(axis=1).sum() >= MIN_CELLS:
            return view
    return None
