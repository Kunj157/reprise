"""Give the robot wrong data during a drive: faults.py FAULTS.json

A fault begins when the robot comes near a place, or with the goal if there is no place.
"""

import json
import math
import sys
from collections import deque
from pathlib import Path

import rclpy
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
from tf2_ros import Buffer, TransformException, TransformListener


class Faults(Node):
    def __init__(self, faults: list[dict]) -> None:
        super().__init__("reprise_faults", parameter_overrides=[Parameter("use_sim_time", value=True)])
        self.waiting = faults
        self.delay = Duration()
        self.goal = False
        self.scans: deque[tuple[Time, LaserScan]] = deque()
        self.places = Buffer()
        self.listener = TransformListener(self.places, self)
        keep = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.create_subscription(PoseStamped, "/reprise/goal", self.on_goal, keep)
        self.position = self.create_publisher(PoseWithCovarianceStamped, "/initialpose", 1)
        if any(fault["kind"] == "late scan" for fault in faults):
            self.scan = self.create_publisher(LaserScan, "/scan", 10)
            self.create_subscription(LaserScan, "/scan_true", self.on_scan, qos_profile_sensor_data)
        self.create_timer(0.02, self.step)

    def on_goal(self, _: PoseStamped) -> None:
        self.goal = True

    def on_scan(self, scan: LaserScan) -> None:
        # The time in the scan stays, as with a slow network or a slow driver.
        self.scans.append((self.get_clock().now() + self.delay, scan))

    def step(self) -> None:
        now = self.get_clock().now()
        while self.scans and self.scans[0][0] <= now:
            self.scan.publish(self.scans.popleft()[1])
        if not self.goal or not self.waiting:
            return
        try:
            seen = self.places.lookup_transform("map", "base_footprint", Time()).transform
        except TransformException:
            return
        x, y = seen.translation.x, seen.translation.y
        yaw = 2 * math.atan2(seen.rotation.z, seen.rotation.w)
        for fault in [*self.waiting]:
            place = fault["at"]
            if place and math.hypot(place["x"] - x, place["y"] - y) > fault["near"]:
                continue
            self.waiting.remove(fault)
            print(f"{fault['kind']} at ({x:.2f}, {y:.2f})", flush=True)
            if fault["kind"] == "late scan":
                self.delay = Duration(seconds=fault["delay"])
            else:
                self.jump(x, y, yaw, fault["offset"])

    def jump(self, x: float, y: float, yaw: float, offset: dict) -> None:
        message = PoseWithCovarianceStamped()
        message.header.frame_id = "map"
        message.header.stamp = self.get_clock().now().to_msg()
        pose = message.pose.pose
        pose.position.x = x + offset["x"] * math.cos(yaw) - offset["y"] * math.sin(yaw)
        pose.position.y = y + offset["x"] * math.sin(yaw) + offset["y"] * math.cos(yaw)
        turned = yaw + offset["yaw"]
        pose.orientation.z, pose.orientation.w = math.sin(turned / 2), math.cos(turned / 2)
        # The localization is sure of the wrong place: 10 cm and 3 degrees.
        message.pose.covariance[0] = message.pose.covariance[7] = 0.01
        message.pose.covariance[35] = 0.003
        self.position.publish(message)


rclpy.init()
rclpy.spin(Faults(json.loads(Path(sys.argv[1]).read_text())))
