#!/usr/bin/env python3
"""Publish the unique base_footprint -> pelvis_link TF edge."""

from __future__ import annotations

import rclpy
from geometry_msgs.msg import TransformStamped
from humanoid_control_msgs.msg import FloatingBaseState
from rclpy.node import Node
from tf2_ros import TransformBroadcaster

from .common import reliable_qos, spin_node


class HumanoidPelvisTfPublisher(Node):
    """Own only the base_footprint-to-pelvis_link transform."""

    def __init__(self) -> None:
        super().__init__("humanoid_pelvis_tf_publisher")

        self.declare_parameter(
            "input_topic",
            "/humanoid/state/floating_base",
        )
        self.declare_parameter(
            "base_footprint_frame_id",
            "base_footprint",
        )
        self.declare_parameter("pelvis_frame_id", "pelvis_link")

        self._broadcaster = TransformBroadcaster(self)
        self.create_subscription(
            FloatingBaseState,
            str(self.get_parameter("input_topic").value),
            self._on_state,
            reliable_qos(10),
        )

        self.get_logger().info(
            "HUMANOID_PELVIS_TF_PUBLISHER STARTED"
        )

    def _on_state(self, message: FloatingBaseState) -> None:
        """Broadcast one transform from the canonical pelvis-relative pose."""

        if hasattr(message, "timing_valid") and not message.timing_valid:
            return

        pose = message.pelvis_pose_in_base_footprint.pose
        transform = TransformStamped()
        transform.header = message.header
        transform.header.frame_id = str(
            self.get_parameter("base_footprint_frame_id").value
        )
        transform.child_frame_id = str(
            self.get_parameter("pelvis_frame_id").value
        )
        transform.transform.translation.x = pose.position.x
        transform.transform.translation.y = pose.position.y
        transform.transform.translation.z = pose.position.z
        transform.transform.rotation = pose.orientation
        self._broadcaster.sendTransform(transform)


def main(args=None) -> None:
    """Run the unique pelvis root-TF owner."""

    rclpy.init(args=args)
    spin_node(HumanoidPelvisTfPublisher())


if __name__ == "__main__":
    main()
