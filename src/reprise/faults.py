"""Find in a recording where the data of the robot was wrong: a jump of its position, or late laser scans."""

import math
from dataclasses import dataclass
from itertools import pairwise
from statistics import median

from reprise.drive import NEAR, Fault, Jump, LateScan
from reprise.geometry import Pose
from reprise.recording import Recording

JUMP_DISTANCE = 0.5  # metres; the localization corrects small errors all the time
JUMP_TURN = 0.5  # radians
LATE = 0.3  # seconds more than before
LATE_SCANS = 5  # a few late scans in a row can come from a busy computer
SILENCE = 0.6  # seconds without any scan; the slowest usual scanner sends 5 scans per second


@dataclass(frozen=True)
class Found:
    time: float
    fault: Fault


def jumps(recording: Recording) -> list[Found]:
    """Return each sudden change between the map and the odometry during the drive."""
    begin, end = recording.goal_time, recording.result_time
    track = recording.odom_in_map
    found = []
    for time, old, new in zip(track.times[1:], track.poses, track.poses[1:], strict=False):
        if begin is None or time <= begin or (end is not None and time >= end):
            continue
        robot = recording.robot_in_odom.at(time)
        if robot is None:
            continue
        before, after = old.then(robot), new.then(robot)
        turn = math.remainder(after.yaw - before.yaw, math.tau)
        if before.distance(after) < JUMP_DISTANCE and abs(turn) < JUMP_TURN:
            continue
        cos, sin = math.cos(before.yaw), math.sin(before.yaw)
        x, y = after.x - before.x, after.y - before.y
        offset = Pose(x * cos + y * sin, y * cos - x * sin, turn)
        found.append(Found(time, Jump(offset, _place(recording, time, before))))
    return found


def late_scan(recording: Recording) -> list[Found]:
    """Return the delay of the laser scans, if they came later from some moment on until the end.

    Nav2 can give up before the first late scan arrives. So the scans after the result count too. If none
    comes at all, the silence is the delay: the true one is at least as long.
    """
    begin, end, scans = recording.goal_time, recording.end, recording.scans
    if begin is None or end is None or len(scans) < 2 * LATE_SCANS:
        return []
    lateness = [scan.arrival - scan.time for scan in scans]
    # The first scans can be slow while all programs start, and a single one can have a wrong clock. So a fast
    # scan, but not the fastest one, shows the usual way.
    usual = sorted(lateness)[len(lateness) // 10]
    first = len(scans)
    while first > 0 and lateness[first - 1] > usual + LATE:
        first -= 1
    late = lateness[first:]
    pause = (scans[first].arrival if late else end) - scans[first - 1].arrival if first else 0.0
    if late and (len(late) >= LATE_SCANS or pause >= SILENCE):
        # The first late scan left the scanner when the fault began.
        time, delay = scans[first].time, median(late) - usual
    elif not late and pause >= SILENCE:
        interval = median(after.time - before.time for before, after in pairwise(scans))
        time, delay = scans[-1].time + interval, end - scans[-1].arrival
    else:
        return []
    if recording.result_time is not None and time >= recording.result_time:
        return []
    time = max(time, begin)
    robot = recording.robot_at(time)
    return [Found(time, LateScan(delay, _place(recording, time, robot) if robot else None))]


def _place(recording: Recording, time: float, robot: Pose) -> Pose | None:
    """Return the place that starts the fault again at the right moment.

    The simulator acts when the robot is NEAR the place, so the place lies in front of the robot. Nothing: the
    fault was there before the robot moved.
    """
    start = recording.robot_at(recording.goal_time) if recording.goal_time is not None else None
    if start and start.distance(robot) < 0.05:
        return None
    ahead = robot.then(Pose(NEAR, 0.0))
    return Pose(ahead.x, ahead.y)
