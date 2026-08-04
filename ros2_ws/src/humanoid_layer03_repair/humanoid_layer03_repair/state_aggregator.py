#!/usr/bin/env python3
"""Layer 03-01 synchronized joint and pelvis-IMU state aggregator.

Inputs
------
/joint_states
    sensor_msgs/msg/JointState

/pelvis_imu_broadcaster/imu
    sensor_msgs/msg/Imu

Outputs
-------
/humanoid/state/synchronized/mujoco
    humanoid_control_msgs/msg/HumanoidState

/diagnostics
    diagnostic_msgs/msg/DiagnosticArray

The node maps joints by name into the frozen 25-joint order. It never trusts
the incoming array order, never invents missing measurements, and never uses
foot F/T, force-z, CoP, simulator-contact truth, or actuator commands.
"""

from __future__ import annotations

import math
from typing import Optional

import rclpy
from diagnostic_msgs.msg import DiagnosticStatus
from humanoid_control_msgs.msg import HumanoidState
from rclpy.node import Node
from sensor_msgs.msg import Imu, JointState

from .common import (
    CANONICAL_JOINT_NAMES,
    finite,
    message_joint_map,
    normalize_quaternion,
    reliable_qos,
    best_effort_qos,
    safe_set,
    time_to_ns,
    diagnostic_array,
    spin_node,
)


class HumanoidStateAggregator(Node):
    """Validate, synchronize, and publish canonical raw robot state."""

    def __init__(self) -> None:
        super().__init__("humanoid_state_aggregator")

        self.declare_parameter("joint_state_topic", "/joint_states")
        self.declare_parameter(
            "pelvis_imu_topic",
            "/pelvis_imu_broadcaster/imu",
        )
        self.declare_parameter(
            "output_topic",
            "/humanoid/state/synchronized/mujoco",
        )
        self.declare_parameter("diagnostics_topic", "/diagnostics")
        self.declare_parameter("pelvis_frame_id", "pelvis_link")
        self.declare_parameter("publish_rate_hz", 100.0)
        self.declare_parameter("diagnostics_rate_hz", 1.0)
        self.declare_parameter("max_joint_age_sec", 0.10)
        self.declare_parameter("max_imu_age_sec", 0.10)
        self.declare_parameter("max_source_skew_sec", 0.03)
        self.declare_parameter("quaternion_norm_tolerance", 0.02)

        publish_rate = float(self.get_parameter("publish_rate_hz").value)
        diagnostics_rate = float(
            self.get_parameter("diagnostics_rate_hz").value
        )

        if publish_rate <= 0.0 or diagnostics_rate <= 0.0:
            raise ValueError("publication rates must be positive")

        self._joint: Optional[JointState] = None
        self._imu: Optional[Imu] = None
        self._sequence = 0
        self._published = 0
        self._rejected = 0
        self._last_reason = "WAITING_FOR_INPUT"

        self._publisher = self.create_publisher(
            HumanoidState,
            str(self.get_parameter("output_topic").value),
            reliable_qos(10),
        )
        self._diagnostics_publisher = self.create_publisher(
            __import__(
                "diagnostic_msgs.msg",
                fromlist=["DiagnosticArray"],
            ).DiagnosticArray,
            str(self.get_parameter("diagnostics_topic").value),
            reliable_qos(10),
        )

        self.create_subscription(
            JointState,
            str(self.get_parameter("joint_state_topic").value),
            self._on_joint_state,
            best_effort_qos(10),
        )
        self.create_subscription(
            Imu,
            str(self.get_parameter("pelvis_imu_topic").value),
            self._on_imu,
            best_effort_qos(10),
        )

        self.create_timer(1.0 / publish_rate, self._publish_snapshot)
        self.create_timer(
            1.0 / diagnostics_rate,
            self._publish_diagnostics,
        )

        self.get_logger().info(
            "LAYER03 REPAIR AGGREGATOR STARTED: "
            f"output={self.get_parameter('output_topic').value}"
        )

    def _on_joint_state(self, message: JointState) -> None:
        """Cache only structurally valid complete JointState messages."""

        try:
            mapping = message_joint_map(message)

            if len(message.position) != 25:
                raise ValueError("position array must contain 25 values")

            if len(message.velocity) != 25:
                raise ValueError("velocity array must contain 25 values")

            if not finite(message.position):
                raise ValueError("position contains nonfinite values")

            if not finite(message.velocity):
                raise ValueError("velocity contains nonfinite values")

            if time_to_ns(message.header.stamp) <= 0:
                raise ValueError("joint timestamp is zero")

            # Touch every canonical entry to prove name-based accessibility.
            for name in CANONICAL_JOINT_NAMES:
                _ = message.position[mapping[name]]
                _ = message.velocity[mapping[name]]

        except ValueError as error:
            self._rejected += 1
            self._last_reason = f"JOINT_REJECTED: {error}"
            return

        self._joint = message

    def _on_imu(self, message: Imu) -> None:
        """Cache only finite, frame-correct, normalizable pelvis IMU data."""

        try:
            expected_frame = str(
                self.get_parameter("pelvis_frame_id").value
            )

            if message.header.frame_id != expected_frame:
                raise ValueError(
                    f"IMU frame {message.header.frame_id!r} "
                    f"does not equal {expected_frame!r}"
                )

            q = (
                message.orientation.x,
                message.orientation.y,
                message.orientation.z,
                message.orientation.w,
            )
            normalized = normalize_quaternion(q)
            norm_error = abs(
                math.sqrt(sum(value * value for value in q)) - 1.0
            )

            if norm_error > float(
                self.get_parameter(
                    "quaternion_norm_tolerance"
                ).value
            ):
                raise ValueError(
                    f"quaternion norm error {norm_error:.6f} exceeds limit"
                )

            if not finite(
                (
                    message.angular_velocity.x,
                    message.angular_velocity.y,
                    message.angular_velocity.z,
                    message.linear_acceleration.x,
                    message.linear_acceleration.y,
                    message.linear_acceleration.z,
                )
            ):
                raise ValueError("IMU vectors contain nonfinite values")

            if time_to_ns(message.header.stamp) <= 0:
                raise ValueError("IMU timestamp is zero")

            # Normalize the cached copy. This correction is bounded by the
            # startup tolerance checked above.
            message.orientation.x = normalized[0]
            message.orientation.y = normalized[1]
            message.orientation.z = normalized[2]
            message.orientation.w = normalized[3]

        except ValueError as error:
            self._rejected += 1
            self._last_reason = f"IMU_REJECTED: {error}"
            return

        self._imu = message

    def _publish_snapshot(self) -> None:
        """Publish one complete fresh synchronized snapshot."""

        if self._joint is None or self._imu is None:
            self._last_reason = "WAITING_FOR_INPUT"
            return

        now_ns = self.get_clock().now().nanoseconds
        joint_ns = time_to_ns(self._joint.header.stamp)
        imu_ns = time_to_ns(self._imu.header.stamp)

        joint_age = max(0.0, (now_ns - joint_ns) / 1.0e9)
        imu_age = max(0.0, (now_ns - imu_ns) / 1.0e9)
        skew = abs(joint_ns - imu_ns) / 1.0e9

        if joint_age > float(
            self.get_parameter("max_joint_age_sec").value
        ):
            self._last_reason = (
                f"JOINT_STALE: age={joint_age:.6f}s"
            )
            return

        if imu_age > float(
            self.get_parameter("max_imu_age_sec").value
        ):
            self._last_reason = f"IMU_STALE: age={imu_age:.6f}s"
            return

        if skew > float(
            self.get_parameter("max_source_skew_sec").value
        ):
            self._last_reason = f"SOURCE_SKEW: skew={skew:.6f}s"
            return

        mapping = message_joint_map(self._joint)

        output = HumanoidState()
        output.header.stamp = (
            self._joint.header.stamp
            if joint_ns >= imu_ns
            else self._imu.header.stamp
        )
        output.header.frame_id = str(
            self.get_parameter("pelvis_frame_id").value
        )

        safe_set(output, "sequence", int(self._sequence))
        safe_set(output, "joint_stamp", self._joint.header.stamp)
        safe_set(output, "imu_stamp", self._imu.header.stamp)
        safe_set(output, "joint_age_sec", float(joint_age))
        safe_set(output, "imu_age_sec", float(imu_age))
        safe_set(output, "source_skew_sec", float(skew))

        output.joint_names = list(CANONICAL_JOINT_NAMES)
        output.position = [
            float(self._joint.position[mapping[name]])
            for name in CANONICAL_JOINT_NAMES
        ]
        output.velocity = [
            float(self._joint.velocity[mapping[name]])
            for name in CANONICAL_JOINT_NAMES
        ]

        effort_valid = (
            len(self._joint.effort) == len(self._joint.name)
            and finite(self._joint.effort)
        )

        if effort_valid:
            output.effort = [
                float(self._joint.effort[mapping[name]])
                for name in CANONICAL_JOINT_NAMES
            ]
        else:
            output.effort = [math.nan] * 25

        safe_set(output, "effort_valid", bool(effort_valid))

        if hasattr(output, "pelvis_orientation"):
            output.pelvis_orientation = self._imu.orientation

        if hasattr(output, "pelvis_angular_velocity"):
            output.pelvis_angular_velocity = (
                self._imu.angular_velocity
            )

        if hasattr(output, "pelvis_linear_acceleration"):
            output.pelvis_linear_acceleration = (
                self._imu.linear_acceleration
            )

        safe_set(output, "joint_state_valid", True)
        safe_set(output, "imu_valid", True)
        safe_set(output, "synchronized", True)

        self._publisher.publish(output)
        self._sequence = (self._sequence + 1) & 0xFFFFFFFFFFFFFFFF
        self._published += 1
        self._last_reason = "HEALTHY"

    def _publish_diagnostics(self) -> None:
        """Publish bounded aggregator health information."""

        level = (
            DiagnosticStatus.OK
            if self._last_reason == "HEALTHY"
            else DiagnosticStatus.WARN
        )

        self._diagnostics_publisher.publish(
            diagnostic_array(
                stamp=self.get_clock().now().to_msg(),
                name="layer03/state_aggregator",
                level=level,
                message=self._last_reason,
                values={
                    "published": self._published,
                    "rejected": self._rejected,
                    "joint_cached": self._joint is not None,
                    "imu_cached": self._imu is not None,
                },
            )
        )


def main(args=None) -> None:
    """Run the Layer 03-01 repair node."""

    rclpy.init(args=args)
    spin_node(HumanoidStateAggregator())


if __name__ == "__main__":
    main()
