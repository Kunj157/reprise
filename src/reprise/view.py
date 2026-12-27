"""Make a file for the Rerun viewer: the recorded drive, and beside it the rebuilt one."""

from pathlib import Path

import numpy as np
import rerun as rr
import rerun.blueprint as rrb
from numpy.typing import NDArray

from reprise.drive import NEAR, Box
from reprise.faults import jumps, late_scan
from reprise.geometry import Pose
from reprise.rebuild import rebuild
from reprise.recording import Recording, RecordingError, Scan
from reprise.signature import STEPS, SUCCEEDED, end_of

VERSION = 1  # change it when the look changes, so that a server makes new files
APPLICATION = "reprise"
TIMELINE = "drive"  # seconds since the goal
STEP = 0.1  # seconds between two positions of the robot
HEIGHT = 0.5
ROBOT_RADIUS = 0.22

type Color = tuple[int, int, int]

WALL = (92, 90, 84)
BOX = (232, 160, 64)
SCAN = (120, 190, 230)
ROBOT = (240, 238, 230)
WAY = (150, 148, 140)
GOAL = (110, 190, 130)
FAILURE = (220, 70, 56)


def write(file: Path, original: Recording, rebuilt: Recording | None = None) -> None:
    """Both drives use one clock that starts with the goal."""
    drives = {"original": original} | ({"rebuilt": rebuilt} if rebuilt else {})
    names = {"original": "Recorded drive", "rebuilt": "Rebuilt from the recording"}
    stream = rr.RecordingStream(APPLICATION, recording_id=file.stem)
    views = [_view(name, names[name], drive) for name, drive in drives.items()]
    blueprint = rrb.Blueprint(
        rrb.Horizontal(*views),
        rrb.TimePanel(state="collapsed", timeline=TIMELINE, loop_mode="all"),
        rrb.BlueprintPanel(state="hidden"),
        rrb.SelectionPanel(state="hidden"),
        rrb.TopPanel(state="hidden"),
        auto_views=False,
    )
    stream.save(file, default_blueprint=blueprint)
    for name, drive in drives.items():
        _drive(stream, name, drive)
    stream.disconnect()


def _view(name: str, title: str, drive: Recording) -> rrb.Spatial3DView:
    if drive.grid is None:
        raise RecordingError("The recording has no map.")
    rows, columns = drive.grid.cells.shape
    x = drive.grid.x + columns * drive.grid.resolution / 2
    y = drive.grid.y + rows * drive.grid.resolution / 2
    size = max(rows, columns) * drive.grid.resolution
    eye = rrb.EyeControls3D(
        position=(x, y - size * 0.42, size * 0.76), look_target=(x, y, 0.0), eye_up=(0.0, 0.0, 1.0)
    )
    return rrb.Spatial3DView(
        origin=name,
        name=title,
        titlebar=False,
        background=(17, 17, 16),
        line_grid=False,
        eye_controls=eye,
    )


def _drive(stream: rr.RecordingStream, name: str, drive: Recording) -> None:
    """Show what the robot knew. After a jump of its position, that is not the true place."""
    world, begin = rebuild(drive), drive.goal_time
    assert begin is not None  # rebuild refuses such a recording
    end = drive.result_time or drive.end or begin

    def at(time: float) -> None:
        stream.set_time(TIMELINE, duration=time - begin)

    stream.log(name, rr.ViewCoordinates.RIGHT_HAND_Z_UP, static=True)
    stream.log(f"{name}/walls", _boxes(world.walls, WALL), static=True)
    goal = rr.Points3D([(world.goal.x, world.goal.y, 0.05)], radii=0.12, colors=[GOAL])
    stream.log(f"{name}/goal", goal, static=True)

    robots = []
    for number in range(int((end - begin) / STEP) + 1):
        time = begin + number * STEP
        if robot := drive.robot_at(time):
            robots.append((time, robot))
    way = []
    for time, robot in robots:
        at(time)
        way.append((robot.x, robot.y, 0.03))
        stream.log(f"{name}/way", rr.LineStrips3D([way], radii=0.02, colors=[WAY]))
        nose = robot.then(Pose(ROBOT_RADIUS * 1.6, 0.0))
        body = rr.Ellipsoids3D(
            centers=[(robot.x, robot.y, 0.15)],
            half_sizes=[(ROBOT_RADIUS, ROBOT_RADIUS, 0.15)],
            colors=[ROBOT],
            fill_mode="solid",
        )
        stream.log(f"{name}/robot", body)
        line = [(robot.x, robot.y, 0.32), (nose.x, nose.y, 0.32)]
        stream.log(f"{name}/robot/front", rr.LineStrips3D([line], radii=0.04, colors=[ROBOT]))
    for scan in drive.scans:
        seen_from = drive.robot_at(scan.time)
        # A late scan reaches the robot after the moment that it shows.
        if seen_from and begin <= scan.arrival <= end:
            at(scan.arrival)
            points = _points(seen_from.then(drive.scanner_on_robot), scan)
            stream.log(f"{name}/scan", rr.Points3D(points, radii=0.03, colors=[SCAN]))

    for number, obstacle in enumerate(world.obstacles):
        place = obstacle.appears_at
        near = (time for time, robot in robots if place is None or robot.distance(place) <= NEAR)
        at(next(near, begin))
        stream.log(f"{name}/boxes/{number}", _boxes([obstacle.box], BOX))
    for fault in (*jumps(drive), *late_scan(drive)):
        if robot := drive.robot_at(fault.time):
            at(fault.time)
            stream.log(f"{name}/fault", _mark(robot, f"{fault.fault.kind} begins"))
    how = end_of(drive)
    if how.result != SUCCEEDED and robots:
        failed = (one.time for one in drive.steps if one.state == "FAILURE" and one.step in STEPS)
        at(next(failed, end))
        place = how.place or robots[-1][1]
        stream.log(f"{name}/failure", _mark(place, f"{how.failed_step or 'Nav2'} failed"))


def _boxes(boxes: list[Box], color: Color) -> rr.Boxes3D:
    return rr.Boxes3D(
        centers=[(box.pose.x, box.pose.y, HEIGHT / 2) for box in boxes],
        half_sizes=[(box.length / 2, box.width / 2, HEIGHT / 2) for box in boxes],
        rotation_axis_angles=[rr.RotationAxisAngle((0, 0, 1), radians=box.pose.yaw) for box in boxes],
        colors=[color] * len(boxes),
        fill_mode="solid",
    )


def _mark(place: Pose, text: str) -> rr.Points3D:
    return rr.Points3D(
        [(place.x, place.y, 1.0)], radii=0.1, colors=[FAILURE], labels=[text], show_labels=True
    )


def _points(scanner: Pose, scan: Scan) -> NDArray[np.float64]:
    seen = np.isfinite(scan.ranges) & (scan.ranges < scan.range_max)
    angles = scanner.yaw + scan.first_angle + np.flatnonzero(seen) * scan.angle_step
    ranges = scan.ranges[seen]
    height = np.full(len(ranges), 0.2)
    return np.column_stack((scanner.x + ranges * np.cos(angles), scanner.y + ranges * np.sin(angles), height))
