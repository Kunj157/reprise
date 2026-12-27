"""Send one goal to Nav2 and publish the goal and its result, because the recorder cannot record actions.

The exit code says only if the drive ended. A goal that Nav2 gives up is a normal end.
"""

import math
import sys

import rclpy
from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseStamped
from nav2_msgs.action import NavigateToPose
from rclpy.action import ActionClient
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile
from std_msgs.msg import String

RESULTS = {
    GoalStatus.STATUS_SUCCEEDED: "succeeded",
    GoalStatus.STATUS_ABORTED: "aborted",
    GoalStatus.STATUS_CANCELED: "canceled",
}


def main() -> None:
    x, y, yaw = (float(value) for value in sys.argv[1:])
    rclpy.init()
    node = rclpy.create_node("reprise_goal", parameter_overrides=[Parameter("use_sim_time", value=True)])
    keep = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
    goals = node.create_publisher(PoseStamped, "/reprise/goal", keep)
    results = node.create_publisher(String, "/reprise/result", keep)
    client = ActionClient(node, NavigateToPose, "navigate_to_pose")

    def wait(seconds: float) -> None:
        done = rclpy.task.Future()
        timer = node.create_timer(seconds, lambda: done.set_result(None))
        rclpy.spin_until_future_complete(node, done)
        node.destroy_timer(timer)

    while not (goals.get_subscription_count() and results.get_subscription_count()):
        rclpy.spin_once(node, timeout_sec=0.2)
    client.wait_for_server()

    request = NavigateToPose.Goal()
    request.pose.header.frame_id = "map"
    request.pose.pose.position.x, request.pose.pose.position.y = x, y
    request.pose.pose.orientation.z, request.pose.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
    while True:
        sent = client.send_goal_async(request)
        rclpy.spin_until_future_complete(node, sent)
        if sent.result().accepted:
            break
        wait(0.5)  # Nav2 refuses goals until it knows where the robot is.
    goals.publish(request.pose)

    end = sent.result().get_result_async()
    rclpy.spin_until_future_complete(node, end)
    results.publish(String(data=RESULTS[end.result().status]))
    wait(2.0)  # The recorder needs time to write the last messages.
    print(RESULTS[end.result().status])


main()
