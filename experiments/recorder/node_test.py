"""Play a robot for the recorder and check its files. It covers what a normal drive does not show.

Usage: node_test.py NEW_FOLDER INSTALL_FOLDER   (runs inside the image, after the recorder was built)
"""

import signal
import subprocess
import sys
import time
from pathlib import Path

import rclpy
import rosbag2_py
from action_msgs.msg import GoalStatus, GoalStatusArray
from geometry_msgs.msg import PoseStamped, TransformStamped
from nav_msgs.msg import OccupancyGrid
from nav_msgs.msg import Path as Route
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.serialization import deserialize_message
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import LaserScan
from tf2_msgs.msg import TFMessage

KEPT = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
ACTIVE, ABORTED = GoalStatus.STATUS_EXECUTING, GoalStatus.STATUS_ABORTED


class Robot:
    def __init__(self) -> None:
        self.node = rclpy.create_node("robot")
        self.now = 100.0
        self.clock = self.node.create_publisher(Clock, "/clock", 10)
        self.status = self.node.create_publisher(GoalStatusArray, "/navigate_to_pose/_action/status", KEPT)
        self.plan = self.node.create_publisher(Route, "/plan", 10)
        self.scans = [self.node.create_publisher(LaserScan, "/scan", 10)]
        self.map = self.node.create_publisher(OccupancyGrid, "/map", KEPT)
        self.map.publish(OccupancyGrid())
        self.fixed = self.node.create_publisher(TFMessage, "/tf_static", KEPT)
        self.fix("base_scan")

    def add_best_effort_scanner(self) -> None:
        only_best_effort = QoSProfile(depth=10, reliability=ReliabilityPolicy.BEST_EFFORT)
        self.scans.append(self.node.create_publisher(LaserScan, "/scan", only_best_effort))

    def fix(self, frame: str) -> None:
        transform = TransformStamped()
        transform.header.frame_id, transform.child_frame_id = "base_link", frame
        self.fixed.publish(TFMessage(transforms=[transform]))

    def live(self, seconds: float) -> None:
        for _ in range(round(seconds * 10)):
            self.now += 0.1
            clock = Clock()
            clock.clock.sec, clock.clock.nanosec = divmod(round(self.now * 1e9), 10**9)
            self.clock.publish(clock)
            for number, scanner in enumerate(self.scans):
                scanner.publish(LaserScan(range_max=float(number)))
            time.sleep(0.1)

    def say(self, *goals: tuple[int, float, int]) -> None:
        message = GoalStatusArray()
        for number, accepted, state in goals:
            status = GoalStatus(status=state)
            status.goal_info.goal_id.uuid[0] = number
            status.goal_info.stamp.sec, status.goal_info.stamp.nanosec = divmod(round(accepted * 1e9), 10**9)
            message.status_list.append(status)
        self.status.publish(message)

    def find_path_to(self, x: float) -> None:
        end = PoseStamped()
        end.pose.position.x = x
        self.plan.publish(Route(poses=[PoseStamped(), end]))


def content(folder: Path) -> dict[str, list[tuple[float, bytes]]]:
    reader = rosbag2_py.SequentialReader()
    storage = rosbag2_py.StorageOptions(uri=str(folder), storage_id="mcap")
    reader.open(storage, rosbag2_py.ConverterOptions("cdr", "cdr"))
    found: dict[str, list[tuple[float, bytes]]] = {}
    while reader.has_next():
        topic, data, stamp = reader.read_next()
        found.setdefault(topic, []).append((stamp / 1e9, data))
    return found


def goal_of(file: dict[str, list[tuple[float, bytes]]]) -> float:
    [(_, data)] = file["/reprise/goal"]
    return float(deserialize_message(data, PoseStamped).pose.position.x)


def scanners_in(file: dict[str, list[tuple[float, bytes]]]) -> set[float]:
    return {deserialize_message(data, LaserScan).range_max for _, data in file["/scan"]}


def main() -> None:
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True)
    settings = folder / "settings.yaml"
    settings.write_text("a: 1\n")
    parameters = {
        "use_sim_time": "true",
        "folder": folder,
        "settings_file": settings,
        "min_free_megabytes": 100,
    }
    pairs = [part for name, value in parameters.items() for part in ("-p", f"{name}:={value}")]
    [program] = Path(sys.argv[2]).glob("**/lib/reprise_recorder/recorder")
    recorder = subprocess.Popen([str(program), "--ros-args", *pairs])

    def files() -> list[Path]:
        return sorted(folder.glob("drive_*"), key=lambda path: path.stat().st_mtime)

    rclpy.init()
    robot = Robot()
    robot.live(4)
    for _ in range(150):
        robot.fix("wheel")
        time.sleep(0.005)
    robot.add_best_effort_scanner()
    robot.live(4)

    # Goal 1 fails, and the robot tries again at once with another goal.
    first = robot.now
    robot.say((1, first, ACTIVE))
    robot.find_path_to(1.0)
    robot.live(2)
    robot.say((1, first, ABORTED))
    robot.live(0.2)
    second = robot.now
    robot.say((1, first, ABORTED), (2, second, ACTIVE))
    robot.find_path_to(2.0)
    robot.live(2)
    assert len(files()) == 1, "goal 1 must give one file"
    one = content(files()[0])
    assert goal_of(one) == 1.0, "the file must hold the goal that failed"
    assert scanners_in(one) == {0.0, 1.0}, "the scanner that came later must be in the file"
    assert len(one["/map"]) == 1
    assert len(one["/tf_static"]) == 2, "a repeated transform must not push out another one"
    assert (files()[0] / "nav2.yaml").exists()

    # Goal 3 replaces goal 2. That is no failure.
    third = robot.now
    robot.say((2, second, ACTIVE), (3, third, ACTIVE))
    robot.live(0.3)
    robot.say((2, second, ABORTED), (3, third, ACTIVE))
    robot.live(2)
    assert len(files()) == 1, "a replaced goal is no failure"

    # The simulation starts again during goal 3. The settings are gone, but the recording must stay.
    robot.now = 1.0
    robot.live(3)
    settings.unlink()
    fourth = robot.now
    robot.say((4, fourth, ACTIVE))
    robot.find_path_to(4.0)
    robot.live(2)
    robot.say((4, fourth, ABORTED))
    robot.live(2)
    assert len(files()) == 2, "a failure after the restart of the clock must give a file"
    two = content(files()[1])
    assert goal_of(two) == 4.0
    assert max(stamp for stamp, _ in two["/scan"]) < 50, "nothing from before the restart"
    assert len(two["/map"]) == 1, "the map must survive the restart"

    # Goal 5 fails before a message shows it active, without a path, and the recorder stops at once.
    fifth = robot.now
    robot.say((5, fifth, ABORTED))
    robot.live(0.2)
    recorder.send_signal(signal.SIGINT)
    assert recorder.wait(timeout=10) == 0
    assert len(files()) == 3, "a failure just before the stop must give a file"
    three = content(files()[2])
    assert "/reprise/goal" not in three, "an unknown goal must not look like a known one"
    assert len(three["/reprise/result"]) == 1
    print("The recorder passed all rare cases.")


if __name__ == "__main__":
    main()
