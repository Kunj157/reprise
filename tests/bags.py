"""Make small recordings by hand."""

import math
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from mcap_ros2.writer import Writer

STAMP = "builtin_interfaces/Time stamp\nstring frame_id"
VECTOR = "float64 x\nfloat64 y\nfloat64 z"
TURN = "float64 x\nfloat64 y\nfloat64 z\nfloat64 w"
TIME = "int32 sec\nuint32 nanosec"


def _with(text: str, **parts: str) -> str:
    return text + "".join(
        f"\n{'=' * 80}\nMSG: {name.replace('__', '/')}\n{body}" for name, body in parts.items()
    )


HEADER = {"std_msgs__Header": STAMP, "builtin_interfaces__Time": TIME}
SCHEMAS = {
    "/tf": (
        "tf2_msgs/msg/TFMessage",
        _with(
            "geometry_msgs/TransformStamped[] transforms",
            geometry_msgs__TransformStamped=(
                "std_msgs/Header header\nstring child_frame_id\ngeometry_msgs/Transform transform"
            ),
            geometry_msgs__Transform="geometry_msgs/Vector3 translation\ngeometry_msgs/Quaternion rotation",
            geometry_msgs__Vector3=VECTOR,
            geometry_msgs__Quaternion=TURN,
            **HEADER,
        ),
    ),
    "/behavior_tree_log": (
        "nav2_msgs/msg/BehaviorTreeLog",
        _with(
            "builtin_interfaces/Time timestamp\nnav2_msgs/BehaviorTreeStatusChange[] event_log",
            nav2_msgs__BehaviorTreeStatusChange=(
                "builtin_interfaces/Time timestamp\nstring node_name\n"
                "string previous_status\nstring current_status"
            ),
            builtin_interfaces__Time=TIME,
        ),
    ),
    "/reprise/goal": (
        "geometry_msgs/msg/PoseStamped",
        _with(
            "std_msgs/Header header\ngeometry_msgs/Pose pose",
            geometry_msgs__Pose="geometry_msgs/Point position\ngeometry_msgs/Quaternion orientation",
            geometry_msgs__Point=VECTOR,
            geometry_msgs__Quaternion=TURN,
            **HEADER,
        ),
    ),
    "/map": (
        "nav_msgs/msg/OccupancyGrid",
        _with(
            "std_msgs/Header header\nnav_msgs/MapMetaData info\nint8[] data",
            nav_msgs__MapMetaData=(
                "builtin_interfaces/Time map_load_time\nfloat32 resolution\nuint32 width\nuint32 height\n"
                "geometry_msgs/Pose origin"
            ),
            geometry_msgs__Pose="geometry_msgs/Point position\ngeometry_msgs/Quaternion orientation",
            geometry_msgs__Point=VECTOR,
            geometry_msgs__Quaternion=TURN,
            **HEADER,
        ),
    ),
    "/reprise/result": ("std_msgs/msg/String", "string data"),
    "/true_pose": ("std_msgs/msg/String", "string data"),
}


def turn(yaw: float) -> dict[str, float]:
    return {"x": 0.0, "y": 0.0, "z": math.sin(yaw / 2), "w": math.cos(yaw / 2)}


def transform(outer: str, inner: str, x: float, y: float, yaw: float = 0.0) -> dict[str, Any]:
    return {
        "header": {"stamp": {"sec": 0, "nanosec": 0}, "frame_id": outer},
        "child_frame_id": inner,
        "transform": {"translation": {"x": x, "y": y, "z": 0.0}, "rotation": turn(yaw)},
    }


def tf(*transforms: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    return "/tf", {"transforms": list(transforms)}


def step(name: str, state: str) -> tuple[str, dict[str, Any]]:
    now = {"sec": 0, "nanosec": 0}
    change = {"timestamp": now, "node_name": name, "previous_status": "RUNNING", "current_status": state}
    return "/behavior_tree_log", {"timestamp": now, "event_log": [change]}


def empty_map(width: int = 80, height: int = 40) -> tuple[str, dict[str, Any]]:
    """A free floor with a wall around it. The origin of the map lies 1 m inside."""
    cells = [
        100 if row in (0, height - 1) or column in (0, width - 1) else 0
        for row in range(height)
        for column in range(width)
    ]
    origin = {"position": {"x": -1.0, "y": -1.0, "z": 0.0}, "orientation": turn(0.0)}
    info = {"map_load_time": {"sec": 0, "nanosec": 0}, "resolution": 0.1, "width": width, "height": height}
    return "/map", {
        "header": {"stamp": {"sec": 0, "nanosec": 0}, "frame_id": "map"},
        "info": info | {"origin": origin},
        "data": cells,
    }


def result(text: str) -> tuple[str, dict[str, Any]]:
    return "/reprise/result", {"data": text}


def write(path: Path, messages: Iterable[tuple[float, tuple[str, dict[str, Any]]]]) -> Path:
    with path.open("wb") as stream:
        writer = Writer(stream)
        schemas = {topic: writer.register_msgdef(*schema) for topic, schema in SCHEMAS.items()}
        for time, (topic, content) in messages:
            nanoseconds = int(time * 1e9)
            stamp = {"sec": nanoseconds // 10**9, "nanosec": nanoseconds % 10**9}
            for part in (content, *content.get("transforms", ())):
                if "header" in part:
                    part["header"]["stamp"] = stamp
            writer.write_message(topic, schemas[topic], content, nanoseconds, nanoseconds)
        writer.finish()
    return path
