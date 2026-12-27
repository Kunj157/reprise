"""Write a drive as files that the simulator and the scenario runner can use."""

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

import numpy as np

from reprise.geometry import Pose
from reprise.recording import ROBOT_TOPICS, Grid

WALL_HEIGHT = 1.0
OBSTACLE_HEIGHT = 0.8
FOLDER = "common.get_scenario_file_directory()"
NEAR = 0.3  # metres between the robot and the place where an obstacle appears
SPAWN_TIME = 0.4  # seconds until the scanner sees it; median of 84 development drives, spread 0.08


@dataclass(frozen=True)
class Box:
    """A box on the floor. `pose` is its middle, `length` goes along its own x axis."""

    pose: Pose
    length: float
    width: float


@dataclass(frozen=True)
class Obstacle:
    """A box that appears when the robot comes near a place. Without a place, it is there from the start."""

    box: Box
    appears_at: Pose | None


@dataclass(frozen=True)
class Jump:
    """The robot suddenly believes that it is at another place. `offset` is the way there from the robot."""

    offset: Pose
    at: Pose | None
    kind: Literal["jump"] = "jump"


@dataclass(frozen=True)
class LateScan:
    """From a place on, each laser scan arrives this many seconds later. The time in it stays correct."""

    delay: float
    at: Pose | None
    kind: Literal["late scan"] = "late scan"


type Fault = Jump | LateScan


@dataclass(frozen=True)
class Drive:
    """All positions are in the frame of the map of the robot."""

    walls: list[Box]
    start: Pose
    goal: Pose
    obstacles: list[Obstacle] = field(default_factory=list)
    faults: list[Fault] = field(default_factory=list)
    """What was wrong with the data of the robot. Without a place, it is wrong from the start of the drive."""


def write(drive: Drive, folder: Path) -> None:
    """Write the world, the obstacles and the scenario. The map and the Nav2 settings go next to them."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "world.sdf").write_text(_world(drive.walls))
    for number, obstacle in enumerate(drive.obstacles):
        (folder / f"obstacle_{number}.sdf").write_text(_obstacle(obstacle.box))
    if drive.faults:
        faults = [asdict(fault) | {"near": NEAR} for fault in drive.faults]
        (folder / "faults.json").write_text(json.dumps(faults, indent=1))
    (folder / "drive.osc").write_text(_scenario(drive))


def load(file: Path) -> Drive:
    """Read a drive from JSON. `dataclasses.asdict` gives the same form."""
    data = json.loads(file.read_text())
    return Drive(
        [_box(wall) for wall in data["walls"]],
        Pose(**data["start"]),
        Pose(**data["goal"]),
        [
            Obstacle(_box(one["box"]), Pose(**one["appears_at"]) if one["appears_at"] else None)
            for one in data["obstacles"]
        ],
        # Scenarios from before version 0.7 have no faults.
        [_fault(one) for one in data.get("faults", [])],
    )


def _fault(data: dict[str, Any]) -> Fault:
    at = Pose(**data["at"]) if data["at"] else None
    if data["kind"] == "jump":
        return Jump(Pose(**data["offset"]), at)
    return LateScan(data["delay"], at)


def _box(data: dict[str, Any]) -> Box:
    return Box(Pose(**data["pose"]), data["length"], data["width"])


def write_map(grid: Grid, folder: Path) -> None:
    """Write the map in the form that the map server of Nav2 reads."""
    grey = np.full(grid.cells.shape, 205, dtype=np.uint8)
    grey[(grid.cells >= 0) & (grid.cells < 25)] = 254
    grey[grid.cells >= 65] = 0
    height, width = grey.shape
    (folder / "map.pgm").write_bytes(f"P5\n{width} {height}\n255\n".encode() + grey[::-1].tobytes())
    (folder / "map.yaml").write_text(
        f"image: map.pgm\nmode: trinary\nresolution: {grid.resolution:.4f}\n"
        f"origin: [{grid.x:.4f}, {grid.y:.4f}, 0]\nnegate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.25\n"
    )


def _world(walls: list[Box]) -> str:
    parts = "\n".join(_shape(f"wall_{number}", wall, WALL_HEIGHT) for number, wall in enumerate(walls))
    return f"""<?xml version="1.0"?>
<sdf version="1.6">
  <world name="default">
    <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
    <plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
    <plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors">
      <render_engine>ogre2</render_engine>
    </plugin>
    <plugin filename="gz-sim-imu-system" name="gz::sim::systems::Imu"/>
    <physics name="3ms" type="ode">
      <max_step_size>0.003</max_step_size>
      <real_time_factor>1</real_time_factor>
    </physics>
    <light name="sun" type="directional">
      <pose>0 0 10 0 0 0</pose>
      <direction>-0.5 0.1 -0.9</direction>
    </light>
    <model name="floor">
      <static>true</static>
      <link name="link">
        <collision name="collision">
          <geometry><plane><normal>0 0 1</normal><size>100 100</size></plane></geometry>
        </collision>
        <visual name="visual">
          <geometry><plane><normal>0 0 1</normal><size>100 100</size></plane></geometry>
        </visual>
      </link>
    </model>
    <model name="walls">
      <static>true</static>
      <link name="link">
{parts}
      </link>
    </model>
  </world>
</sdf>
"""


def _obstacle(box: Box) -> str:
    # The scenario moves the model to its place. The turn stays in here.
    turned = Box(Pose(0.0, 0.0, box.pose.yaw), box.length, box.width)
    return f"""<?xml version="1.0"?>
<sdf version="1.6">
  <model name="obstacle">
    <static>true</static>
    <link name="link">
{_shape("box", turned, OBSTACLE_HEIGHT)}
    </link>
  </model>
</sdf>
"""


def _shape(name: str, box: Box, height: float) -> str:
    pose = f"<pose>{box.pose.x:.4f} {box.pose.y:.4f} {height / 2} 0 0 {box.pose.yaw:.4f}</pose>"
    size = f"<geometry><box><size>{box.length:.4f} {box.width:.4f} {height}</size></box></geometry>"
    return "\n".join(
        f'        <{kind} name="{name}_{kind}">{pose}{size}</{kind}>' for kind in ("collision", "visual")
    )


def _scenario(drive: Drive) -> str:
    actors = "".join(f"    obstacle_{number}: osc_actor\n" for number in range(len(drive.obstacles)))
    appear = "".join(_appear(number, obstacle) for number, obstacle in enumerate(drive.obstacles))
    start, goal = drive.start, drive.goal
    late = any(isinstance(fault, LateScan) for fault in drive.faults)
    robot = "late_scan" if late else "waffle"
    scans = ""
    if late:
        bridge = "/scan_true@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan"
        command = f"ros2 run ros_gz_bridge parameter_bridge {bridge}"
        scans = f"        run_process('{command}', wait_for_shutdown: false)\n"
    faults = ""
    if drive.faults:
        node = f"'python3 /reprise/sim/faults.py ' + {FOLDER} + '/faults.json'"
        faults = f"        run_process({node}, wait_for_shutdown: false)\n"
    topics = ", ".join(f"'{topic}'" for topic in sorted(ROBOT_TOPICS))
    # The recorder waits until all topics exist, and Nav2 opens some of them only when it knows its place.
    # So everything starts at the same time. The goal waits for the recorder and for Nav2.
    # The launch file can start Gazebo too, but sometimes it does so before the world file exists.
    return f"""import osc.helpers
import osc.ros
import osc.nav2
import osc.gazebo

scenario drive:
    timeout(400s)
    robot: differential_drive_robot
{actors}    do serial:
        run_process('gz sim -r -s ' + {FOLDER} + '/world.sdf', wait_for_shutdown: false)
{scans}{faults}        ros_launch('nav2_bringup', 'tb3_simulation_launch.py', [
            key_value('use_simulator', 'False'),
            key_value('use_rviz', 'False'),
            key_value('robot_sdf', '/reprise/sim/{robot}.sdf.xacro'),
            key_value('map', {FOLDER} + '/map.yaml'),
            key_value('params_file', {FOLDER} + '/nav2.yaml'),
            key_value('x_pose', '{start.x:.3f}'),
            key_value('y_pose', '{start.y:.3f}'),
            key_value('yaw', '{start.yaw:.4f}')
        ], wait_for_shutdown: false)
        parallel:
            bag_record([{topics}], storage: 'mcap', use_sim_time: true)
            robot.init_nav2({_pose(start)})
            run_process('python3 /reprise/sim/goal.py {goal.x:.3f} {goal.y:.3f} {goal.yaw:.4f}')
{appear}"""


def _appear(number: int, obstacle: Obstacle) -> str:
    place = obstacle.appears_at
    near = ""
    if place:
        near = (
            f"                robot.tf_close_to(threshold: {NEAR}m, "
            f"reference_point: position_3d(x: {place.x:.3f}m, y: {place.y:.3f}m))\n"
        )
    pose = _pose(Pose(obstacle.box.pose.x, obstacle.box.pose.y))
    model = f"'file://' + {FOLDER} + '/obstacle_{number}.sdf'"
    return f"            serial:\n{near}                obstacle_{number}.spawn({pose}, {model})\n"


def _pose(pose: Pose) -> str:
    position = f"position_3d(x: {pose.x:.3f}m, y: {pose.y:.3f}m)"
    return f"pose_3d({position}, orientation_3d(yaw: {pose.yaw:.4f}rad))"
