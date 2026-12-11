"""Validate position-only hand trajectories for offline preview."""

from functools import partial
from math import isfinite
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint
import yaml


def validate_trajectory(request, joints):
    """Return a candidate in contract order, or reject an invalid request."""
    names = [joint["name"] for joint in joints]
    if len(request.joint_names) != len(names) or set(request.joint_names) != set(names):
        raise ValueError("request must include every joint of this hand exactly once")
    if request.header.stamp.sec or request.header.stamp.nanosec:
        raise ValueError("preview accepts only relative trajectories with a zero header stamp")
    if len(request.points) < 2:
        raise ValueError("request must include a starting pose and at least one target")

    indices = [request.joint_names.index(name) for name in names]
    candidate = JointTrajectory(joint_names=names)
    previous_time_ns = -1
    previous_positions = None
    for index, point in enumerate(request.points):
        if (
            len(point.positions) != len(names)
            or point.velocities or point.accelerations or point.effort
        ):
            raise ValueError(f"point {index} must provide only one position per joint")
        duration = point.time_from_start
        time_ns = duration.sec * 1_000_000_000 + duration.nanosec
        if duration.nanosec >= 1_000_000_000 or (
            time_ns <= previous_time_ns or (index == 0 and time_ns != 0)
        ):
            raise ValueError("point times must start at zero and increase strictly")

        positions = [point.positions[i] for i in indices]
        duration_sec = (time_ns - previous_time_ns) / 1_000_000_000
        for joint_index, (joint, position) in enumerate(zip(joints, positions)):
            name = joint["name"]
            if not isfinite(position) or not (
                joint["min_position_rad"] <= position <= joint["max_position_rad"]
            ):
                raise ValueError(f"point {index} position outside preview limits for {name}")
            if previous_positions is not None:
                distance = abs(position - previous_positions[joint_index])
                if distance > joint["max_velocity_rad_s"] * duration_sec:
                    raise ValueError(
                        f"segment ending at point {index} exceeds velocity limit for {name}"
                    )

        candidate.points.append(JointTrajectoryPoint(
            positions=positions, time_from_start=point.time_from_start
        ))
        previous_time_ns, previous_positions = time_ns, positions
    return candidate


class HandControllerNode(Node):
    """Publish hand candidates on preview topics with no actuator connection."""

    def __init__(self):
        super().__init__("hand_controller_node")
        config = Path(get_package_share_directory("humanoid_control")) / "config"
        with (config / "asimov_v1_hand_joint_contract.yaml").open(encoding="utf-8") as stream:
            contract = yaml.safe_load(stream)["hand_joint_contract"]

        for side in ("left", "right"):
            hand = contract[f"{side}_hand"]
            joints = sorted(hand["joints"], key=lambda joint: joint["index"])
            namespace = hand["namespace"]
            publisher = self.create_publisher(
                JointTrajectory, f"{namespace}/trajectory_candidate", 1
            )

            self.create_subscription(
                JointTrajectory,
                f"{namespace}/trajectory_request",
                partial(self.on_request, joints=joints, publisher=publisher, side=side),
                1,
            )

    def on_request(self, request, *, joints, publisher, side):
        try:
            candidate = validate_trajectory(request, joints)
        except ValueError as error:
            self.get_logger().warning(f"Rejected {side} hand preview: {error}")
            return
        publisher.publish(candidate)


def main():
    rclpy.init()
    node = None
    try:
        node = HandControllerNode()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()
