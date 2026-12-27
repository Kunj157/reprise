"""Read what a robot logged during one drive.

This module reads only topics that a real robot also has. It is the only input of the rebuild.
"""

import math
from bisect import bisect_right
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from mcap.reader import make_reader
from mcap_ros2.decoder import DecoderFactory
from numpy.typing import NDArray

from reprise.geometry import Pose, yaw_of

GOAL_TOPIC = "/reprise/goal"
RESULT_TOPIC = "/reprise/result"
ROBOT_TOPICS = frozenset(
    {
        "/scan",
        "/odom",
        "/tf",
        "/tf_static",
        "/map",
        "/cmd_vel",
        "/behavior_tree_log",
        GOAL_TOPIC,
        RESULT_TOPIC,
    }
)

MAP_FRAME = "map"
ODOM_FRAME = "odom"
ROBOT_FRAMES = ("base_footprint", "base_link")
SCANNER_FRAME = "base_scan"


class RecordingError(Exception):
    pass


@dataclass(frozen=True)
class Grid:
    """The map of the robot. Row 0 is the lowest y. 100 is a wall, 0 is free, -1 is unknown."""

    cells: NDArray[np.int8]
    resolution: float
    x: float
    y: float


@dataclass(frozen=True)
class Scan:
    time: float
    """When the scanner measured."""
    arrival: float
    """When the robot got the scan."""
    ranges: NDArray[np.float64]
    first_angle: float
    angle_step: float
    range_max: float


@dataclass(frozen=True)
class StepChange:
    """A step of the behaviour tree of Nav2 got a new state."""

    time: float
    step: str
    state: str


@dataclass
class Track:
    """The poses of one frame inside another over time."""

    times: list[float] = field(default_factory=list)
    poses: list[Pose] = field(default_factory=list)

    def add(self, time: float, pose: Pose) -> None:
        self.times.append(time)
        self.poses.append(pose)

    def at(self, time: float) -> Pose | None:
        """Return the last pose that was known at this time."""
        index = bisect_right(self.times, time)
        return self.poses[index - 1] if index else None

    def between(self, time: float) -> Pose | None:
        """Return the pose at this time, on a line between the two poses around it."""
        index = bisect_right(self.times, time)
        if index == 0:
            return None
        before = self.poses[index - 1]
        if index == len(self.times):
            return before
        after = self.poses[index]
        part = (time - self.times[index - 1]) / (self.times[index] - self.times[index - 1])
        return Pose(
            before.x + part * (after.x - before.x),
            before.y + part * (after.y - before.y),
            before.yaw + part * math.remainder(after.yaw - before.yaw, math.tau),
        )


@dataclass
class Recording:
    grid: Grid | None = None
    scans: list[Scan] = field(default_factory=list)
    steps: list[StepChange] = field(default_factory=list)
    goal: Pose | None = None
    goal_time: float | None = None
    result: str | None = None
    result_time: float | None = None
    end: float | None = None
    """Time of the last message. A recorder goes on for a moment after the result."""
    odom_in_map: Track = field(default_factory=Track)
    robot_in_odom: Track = field(default_factory=Track)
    scanner_on_robot: Pose = field(default_factory=lambda: Pose(0.0, 0.0))

    def robot_at(self, time: float) -> Pose | None:
        """Return where the robot believed to be on the map."""
        odom = self.odom_in_map.at(time)
        robot = self.robot_in_odom.at(time)
        return odom.then(robot) if odom and robot else None


def read(path: Path) -> Recording:
    """Read an MCAP file, or the folder that rosbag2 made."""
    files = sorted(path.glob("*.mcap")) if path.is_dir() else [path]
    if not files:
        raise RecordingError(f"{path} holds no MCAP file.")
    recording = Recording()
    for file in files:
        with file.open("rb") as stream:
            reader = make_reader(stream, decoder_factories=[DecoderFactory()])
            for _, channel, message, content in reader.iter_decoded_messages():
                if channel.topic not in ROBOT_TOPICS:
                    raise RecordingError(f"{channel.topic} is not a topic that a real robot logs.")
                _add(recording, channel.topic, message.log_time / 1e9, content)
                recording.end = max(recording.end or 0.0, message.log_time / 1e9)
    return recording


def _add(recording: Recording, topic: str, time: float, content: Any) -> None:
    match topic:
        case "/tf" | "/tf_static":
            for transform in content.transforms:
                _add_transform(recording, time, transform)
        case "/scan":
            recording.scans.append(
                Scan(
                    _seconds(content.header.stamp),
                    time,
                    np.asarray(content.ranges, dtype=np.float64),
                    content.angle_min,
                    content.angle_increment,
                    content.range_max,
                )
            )
        case "/map":
            info = content.info
            cells = np.asarray(content.data, dtype=np.int8).reshape(info.height, info.width)
            recording.grid = Grid(cells, info.resolution, info.origin.position.x, info.origin.position.y)
        case "/behavior_tree_log":
            recording.steps.extend(
                StepChange(time, event.node_name, event.current_status) for event in content.event_log
            )
        case "/reprise/goal":
            recording.goal = _pose(content.pose.position, content.pose.orientation)
            recording.goal_time = time
        case "/reprise/result":
            recording.result = content.data
            recording.result_time = time


def _add_transform(recording: Recording, time: float, transform: Any) -> None:
    outer, inner = transform.header.frame_id, transform.child_frame_id
    pose = _pose(transform.transform.translation, transform.transform.rotation)
    if (outer, inner) == (MAP_FRAME, ODOM_FRAME):
        recording.odom_in_map.add(time, pose)
    elif outer == ODOM_FRAME and inner in ROBOT_FRAMES:
        recording.robot_in_odom.add(_seconds(transform.header.stamp), pose)
    elif outer in ROBOT_FRAMES and inner == SCANNER_FRAME:
        recording.scanner_on_robot = pose


def _pose(position: Any, turn: Any) -> Pose:
    return Pose(position.x, position.y, yaw_of(turn.x, turn.y, turn.z, turn.w))


def _seconds(stamp: Any) -> float:
    return float(stamp.sec + stamp.nanosec / 1e9)
