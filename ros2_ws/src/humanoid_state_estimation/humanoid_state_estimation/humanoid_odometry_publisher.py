#!/usr/bin/env python3
"""Publish nav_msgs/Odometry from FloatingBaseState.

The FloatingBaseState remains the source of truth.

This node:
- preserves the estimator timestamp;
- copies the odom-to-base_footprint pose;
- publishes zero twist with large uncertainty because the compact estimator
  does not yet provide a validated base_footprint twist;
- does not publish TF;
- has no actuator authority.
"""

from __future__ import annotations

from typing import Optional, Sequence

import rclpy
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)

from humanoid_control_msgs.msg import FloatingBaseState


class HumanoidOdometryPublisher(Node):
    """Convert FloatingBaseState into nav_msgs/Odometry."""

    def __init__(self) -> None:
        super().__init__(
            "humanoid_odometry_publisher"
        )

        self.declare_parameter(
            "floating_base_state_topic",
            "/humanoid/state/floating_base",
        )

        self.declare_parameter(
            "odometry_topic",
            "/odom",
        )

        self.declare_parameter(
            "odom_frame_id",
            "odom",
        )

        self.declare_parameter(
            "base_footprint_frame_id",
            "base_footprint",
        )

        self.floating_base_state_topic = str(
            self.get_parameter(
                "floating_base_state_topic"
            ).value
        )

        self.odometry_topic = str(
            self.get_parameter(
                "odometry_topic"
            ).value
        )

        self.odom_frame_id = str(
            self.get_parameter(
                "odom_frame_id"
            ).value
        )

        self.base_footprint_frame_id = str(
            self.get_parameter(
                "base_footprint_frame_id"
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

        output_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.publisher = self.create_publisher(
            Odometry,
            self.odometry_topic,
            output_qos,
        )

        self.subscription = self.create_subscription(
            FloatingBaseState,
            self.floating_base_state_topic,
            self._state_callback,
            input_qos,
        )

        self.get_logger().info(
            "HUMANOID_ODOMETRY_PUBLISHER STARTED: "
            f"input={self.floating_base_state_topic} "
            f"output={self.odometry_topic} "
            f"frame={self.odom_frame_id} "
            f"child={self.base_footprint_frame_id}"
        )

    def _validate_configuration(self) -> None:
        """Reject empty topic or frame parameters."""

        for name, value in (
            (
                "floating_base_state_topic",
                self.floating_base_state_topic,
            ),
            (
                "odometry_topic",
                self.odometry_topic,
            ),
            (
                "odom_frame_id",
                self.odom_frame_id,
            ),
            (
                "base_footprint_frame_id",
                self.base_footprint_frame_id,
            ),
        ):
            if not value.strip():
                raise ValueError(
                    f"{name} must not be empty."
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

    @staticmethod
    def _copy_pose(
        destination,
        source,
    ) -> None:
        """Copy a geometry pose."""

        destination.position.x = float(
            source.position.x
        )

        destination.position.y = float(
            source.position.y
        )

        destination.position.z = float(
            source.position.z
        )

        destination.orientation.x = float(
            source.orientation.x
        )

        destination.orientation.y = float(
            source.orientation.y
        )

        destination.orientation.z = float(
            source.orientation.z
        )

        destination.orientation.w = float(
            source.orientation.w
        )

    @staticmethod
    def _copy_covariance(
        destination,
        source: Sequence[float],
    ) -> None:
        """Copy a six-by-six covariance matrix."""

        if len(source) != 36:
            raise ValueError(
                "Pose covariance must contain 36 values."
            )

        for index in range(36):
            destination[index] = float(
                source[index]
            )

    @staticmethod
    def _set_unknown_twist_covariance(
        covariance,
    ) -> None:
        """Represent unavailable twist with large covariance."""

        for index in range(36):
            covariance[index] = 0.0

        for diagonal_index in range(6):
            covariance[
                diagonal_index * 6
                + diagonal_index
            ] = 1.0e6

    def _reject(
        self,
        reason: str,
    ) -> None:
        """Record a rejected estimator state."""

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
        """Publish one odometry message."""

        self.received_count += 1

        if not bool(
            message.timing_valid
        ):
            self._reject(
                "timing_valid is false"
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

        output = Odometry()

        self._copy_stamp(
            output.header.stamp,
            message.header.stamp,
        )

        output.header.frame_id = (
            self.odom_frame_id
        )

        output.child_frame_id = (
            self.base_footprint_frame_id
        )

        self._copy_pose(
            output.pose.pose,
            message
            .base_footprint_pose_in_odom
            .pose,
        )

        self._copy_covariance(
            output.pose.covariance,
            message
            .base_footprint_pose_in_odom
            .covariance,
        )

        output.twist.twist.linear.x = 0.0
        output.twist.twist.linear.y = 0.0
        output.twist.twist.linear.z = 0.0

        output.twist.twist.angular.x = 0.0
        output.twist.twist.angular.y = 0.0
        output.twist.twist.angular.z = 0.0

        self._set_unknown_twist_covariance(
            output.twist.covariance
        )

        self.publisher.publish(
            output
        )

        self.published_count += 1

        if (
            not bool(
                message.position_valid
            )
            and not self.degraded_warning_reported
        ):
            self.degraded_warning_reported = True

            self.get_logger().warning(
                "Publishing degraded odometry: "
                "position_valid=false. "
                "The pose is structural and must not "
                "be treated as validated translation."
            )

        if self.published_count == 1:
            self.get_logger().info(
                "Published first Odometry message."
            )

        elif self.published_count % 500 == 0:
            self.get_logger().info(
                "HUMANOID_ODOMETRY_PUBLISHER STATUS: "
                f"received={self.received_count} "
                f"published={self.published_count} "
                f"rejected={self.rejected_count}"
            )


def main(
    args: Optional[list[str]] = None,
) -> None:
    """Run the odometry publisher."""

    rclpy.init(
        args=args
    )

    node: Optional[
        HumanoidOdometryPublisher
    ] = None

    try:
        node = HumanoidOdometryPublisher()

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
                "odometry publisher"
            )

            node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()