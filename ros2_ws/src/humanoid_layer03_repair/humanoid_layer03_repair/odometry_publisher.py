#!/usr/bin/env python3
"""Publish standard nav_msgs/Odometry from canonical FloatingBaseState."""

from __future__ import annotations

import copy

import rclpy
from humanoid_control_msgs.msg import FloatingBaseState
from nav_msgs.msg import Odometry
from rclpy.node import Node

from .common import reliable_qos, spin_node


class HumanoidOdometryPublisher(Node):
    """Adapt the canonical root state into the standard /odom interface."""

    def __init__(self) -> None:
        super().__init__("humanoid_odometry_publisher")

        self.declare_parameter(
            "input_topic",
            "/humanoid/state/floating_base",
        )
        self.declare_parameter("output_topic", "/odom")
        self.declare_parameter("odom_frame_id", "odom")
        self.declare_parameter(
            "base_footprint_frame_id",
            "base_footprint",
        )

        self._publisher = self.create_publisher(
            Odometry,
            str(self.get_parameter("output_topic").value),
            reliable_qos(10),
        )
        self.create_subscription(
            FloatingBaseState,
            str(self.get_parameter("input_topic").value),
            self._on_state,
            reliable_qos(10),
        )

        self.get_logger().info(
            "HUMANOID_ODOMETRY_PUBLISHER STARTED"
        )

    def _on_state(self, message: FloatingBaseState) -> None:
        """Publish one odometry representation from the same canonical state."""

        output = Odometry()
        output.header = copy.deepcopy(message.header)
        output.header.frame_id = str(
            self.get_parameter("odom_frame_id").value
        )
        output.child_frame_id = str(
            self.get_parameter("base_footprint_frame_id").value
        )
        output.pose = copy.deepcopy(
            message.base_footprint_pose_in_odom
        )

        # The canonical twist is the pelvis twist expressed in pelvis_link.
        # In this orientation-only repair mode, linear velocity is zero and
        # invalid with large covariance. Copying it preserves that explicit
        # uncertainty instead of inventing planar motion.
        output.twist = copy.deepcopy(message.pelvis_twist_in_pelvis)
        self._publisher.publish(output)


def main(args=None) -> None:
    """Run the standard odometry adapter."""

    rclpy.init(args=args)
    spin_node(HumanoidOdometryPublisher())


if __name__ == "__main__":
    main()
