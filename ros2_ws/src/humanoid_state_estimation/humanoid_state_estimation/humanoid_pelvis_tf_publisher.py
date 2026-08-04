#!/usr/bin/env python3
"""Publish the base_footprint-to-pelvis_link transform.

Transform ownership:

    base_footprint -> pelvis_link

This node does not publish articulated joint transforms.
"""

from __future__ import annotations

from typing import Optional

import rclpy
from geometry_msgs.msg import TransformStamped
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from tf2_ros import TransformBroadcaster

from humanoid_control_msgs.msg import FloatingBaseState


class HumanoidPelvisTfPublisher(Node):
    """Own and publish only base_footprint-to-pelvis_link."""

    def __init__(self) -> None:
        super().__init__(
            "humanoid_pelvis_tf_publisher"
        )

        self.declare_parameter(
            "floating_base_state_topic",
            "/humanoid/state/floating_base",
        )

        self.declare_parameter(
            "base_footprint_frame_id",
            "base_footprint",
        )

        self.declare_parameter(
            "pelvis_frame_id",
            "pelvis_link",
        )

        self.floating_base_state_topic = str(
            self.get_parameter(
                "floating_base_state_topic"
            ).value
        )

        self.base_footprint_frame_id = str(
            self.get_parameter(
                "base_footprint_frame_id"
            ).value
        )

        self.pelvis_frame_id = str(
            self.get_parameter(
                "pelvis_frame_id"
            ).value
        )

        self._validate_configuration()

        self.received_count = 0
        self.published_count = 0
        self.rejected_count = 0
        self.degraded_warning_reported = False

        input_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.transform_broadcaster = (
            TransformBroadcaster(
                self
            )
        )

        self.subscription = self.create_subscription(
            FloatingBaseState,
            self.floating_base_state_topic,
            self._state_callback,
            input_qos,
        )

        self.get_logger().info(
            "HUMANOID_PELVIS_TF_PUBLISHER STARTED: "
            f"input={self.floating_base_state_topic} "
            f"transform="
            f"{self.base_footprint_frame_id}"
            "->"
            f"{self.pelvis_frame_id}"
        )

    def _validate_configuration(self) -> None:
        """Validate topics and frames."""

        for name, value in (
            (
                "floating_base_state_topic",
                self.floating_base_state_topic,
            ),
            (
                "base_footprint_frame_id",
                self.base_footprint_frame_id,
            ),
            (
                "pelvis_frame_id",
                self.pelvis_frame_id,
            ),
        ):
            if not value.strip():
                raise ValueError(
                    f"{name} must not be empty."
                )

        if (
            self.base_footprint_frame_id
            == self.pelvis_frame_id
        ):
            raise ValueError(
                "base_footprint_frame_id and "
                "pelvis_frame_id must be different."
            )

    @staticmethod
    def _stamp_to_nanoseconds(stamp) -> int:
        """Convert a ROS timestamp to nanoseconds."""

        return (
            int(stamp.sec) * 1_000_000_000
            + int(stamp.nanosec)
        )

    @staticmethod
    def _copy_stamp(
        destination,
        source,
    ) -> None:
        """Copy a ROS timestamp."""

        destination.sec = int(
            source.sec
        )

        destination.nanosec = int(
            source.nanosec
        )

    def _reject(
        self,
        reason: str,
    ) -> None:
        """Record a rejected input."""

        self.rejected_count += 1

        if (
            self.rejected_count == 1
            or self.rejected_count % 100 == 0
        ):
            self.get_logger().warning(
                "Rejected FloatingBaseState: "
                f"{reason}; "
                f"received={self.received_count} "
                f"published={self.published_count} "
                f"rejected={self.rejected_count}"
            )

    def _state_callback(
        self,
        message: FloatingBaseState,
    ) -> None:
        """Publish base_footprint-to-pelvis_link."""

        self.received_count += 1

        if not bool(
            message.timing_valid
        ):
            self._reject(
                "timing_valid is false"
            )
            return

        if not bool(
            message.orientation_valid
        ):
            self._reject(
                "orientation_valid is false"
            )
            return

        if (
            self._stamp_to_nanoseconds(
                message.header.stamp
            )
            <= 0
        ):
            self._reject(
                "header timestamp is invalid"
            )
            return

        pose = (
            message
            .pelvis_pose_in_base_footprint
            .pose
        )

        transform = TransformStamped()

        self._copy_stamp(
            transform.header.stamp,
            message.header.stamp,
        )

        transform.header.frame_id = (
            self.base_footprint_frame_id
        )

        transform.child_frame_id = (
            self.pelvis_frame_id
        )

        transform.transform.translation.x = float(
            pose.position.x
        )

        transform.transform.translation.y = float(
            pose.position.y
        )

        transform.transform.translation.z = float(
            pose.position.z
        )

        transform.transform.rotation.x = float(
            pose.orientation.x
        )

        transform.transform.rotation.y = float(
            pose.orientation.y
        )

        transform.transform.rotation.z = float(
            pose.orientation.z
        )

        transform.transform.rotation.w = float(
            pose.orientation.w
        )

        self.transform_broadcaster.sendTransform(
            transform
        )

        self.published_count += 1

        if (
            not bool(
                message.height_valid
            )
            and not self.degraded_warning_reported
        ):
            self.degraded_warning_reported = True

            self.get_logger().warning(
                "Publishing structural "
                "base_footprint->pelvis_link TF while "
                "height_valid=false. "
                "Pelvis translation is not yet validated."
            )

        if self.published_count == 1:
            self.get_logger().info(
                "Published first "
                "base_footprint->pelvis_link transform."
            )


def main(
    args: Optional[list[str]] = None,
) -> None:
    """Run the pelvis TF publisher."""

    rclpy.init(
        args=args
    )

    node: Optional[
        HumanoidPelvisTfPublisher
    ] = None

    try:
        node = HumanoidPelvisTfPublisher()

        rclpy.spin(
            node
        )

    except (
        KeyboardInterrupt,
        ExternalShutdownException,
    ):
        pass

    finally:
        if node is not None:
            node.get_logger().info(
                "Shutting down humanoid "
                "pelvis TF publisher"
            )

            node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()