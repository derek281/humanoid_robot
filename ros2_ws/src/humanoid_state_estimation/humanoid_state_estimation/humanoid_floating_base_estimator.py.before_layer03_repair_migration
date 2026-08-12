#!/usr/bin/env python3
"""Layer 03-03 non-circular floating-base estimator.

This repaired estimator intentionally consumes only the canonical
``HumanoidState`` stream. Layer 03-04 is downstream and is not fed back into
this node. That removes the historical circular dependency:

    floating base -> contact -> floating base

The estimator publishes an orientation-and-height state in declared DEGRADED
mode. It does not fabricate observable planar position or linear velocity.
Those fields remain invalid with large covariance until a later translational
aiding source is integrated deliberately.
"""

from __future__ import annotations

import math
from typing import Optional

import rclpy
from diagnostic_msgs.msg import DiagnosticStatus
from humanoid_control_msgs.msg import FloatingBaseState, HumanoidState
from rclpy.node import Node

from .common import (
    copy_quaternion,
    diagonal_covariance,
    diagnostic_array,
    finite,
    normalize_quaternion,
    quaternion_from_message,
    quaternion_inverse,
    quaternion_multiply,
    quaternion_to_rpy,
    reliable_qos,
    safe_constant,
    safe_set,
    time_to_ns,
    yaw_quaternion,
    spin_node,
)


class HumanoidFloatingBaseEstimator(Node):
    """Publish conservative orientation-only root state."""

    def __init__(self) -> None:
        super().__init__("humanoid_floating_base_estimator")

        self.declare_parameter(
            "input_topic",
            "/humanoid/state/synchronized",
        )
        self.declare_parameter(
            "output_topic",
            "/humanoid/state/floating_base",
        )
        self.declare_parameter("diagnostics_topic", "/diagnostics")
        self.declare_parameter("odom_frame_id", "odom")
        self.declare_parameter(
            "base_footprint_frame_id",
            "base_footprint",
        )
        self.declare_parameter("pelvis_frame_id", "pelvis_link")
        self.declare_parameter("nominal_pelvis_height_m", 0.596347328087)
        self.declare_parameter("max_input_age_sec", 0.15)

        self._sequence = 0
        self._epoch = 0
        self._last_stamp_ns: Optional[int] = None
        self._initial_yaw_rad: Optional[float] = None
        self._published = 0
        self._rejected = 0
        self._last_reason = "WAITING_FOR_INPUT"

        self._publisher = self.create_publisher(
            FloatingBaseState,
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
            HumanoidState,
            str(self.get_parameter("input_topic").value),
            self._on_state,
            reliable_qos(10),
        )
        self.create_timer(1.0, self._publish_diagnostics)

        self.get_logger().info(
            "HUMANOID_FLOATING_BASE_ESTIMATOR STARTED: "
            "mode=orientation_only_degraded; "
            "Layer 03-04 contact is downstream only"
        )

    def _on_state(self, message: HumanoidState) -> None:
        """Build one conservative root estimate from canonical IMU state."""

        try:
            if hasattr(message, "imu_valid") and not message.imu_valid:
                raise ValueError("imu_valid is false")

            if hasattr(message, "synchronized") and not message.synchronized:
                raise ValueError("synchronized is false")

            stamp_ns = time_to_ns(message.header.stamp)

            if stamp_ns <= 0:
                raise ValueError("header timestamp is zero")

            if (
                self._last_stamp_ns is not None
                and stamp_ns < self._last_stamp_ns
            ):
                self._epoch = (self._epoch + 1) & 0xFFFFFFFF
                self._sequence = 0

            if (
                self._last_stamp_ns is not None
                and stamp_ns == self._last_stamp_ns
            ):
                return

            source_age = max(
                0.0,
                (
                    self.get_clock().now().nanoseconds - stamp_ns
                ) / 1.0e9,
            )

            if source_age > float(
                self.get_parameter("max_input_age_sec").value
            ):
                raise ValueError(
                    f"input is stale: {source_age:.6f}s"
                )

            if not hasattr(message, "pelvis_orientation"):
                raise ValueError(
                    "HumanoidState has no pelvis_orientation field"
                )

            pelvis_q_sensor = normalize_quaternion(
                quaternion_from_message(message.pelvis_orientation)
            )
            roll, pitch, yaw_sensor = quaternion_to_rpy(
                pelvis_q_sensor
            )

            # The odom heading is zero at estimator initialization. Remove
            # the initial sensor yaw before decomposing the root frames.
            if self._initial_yaw_rad is None:
                self._initial_yaw_rad = yaw_sensor

            reference_inverse = quaternion_inverse(
                yaw_quaternion(self._initial_yaw_rad)
            )
            pelvis_q = normalize_quaternion(
                quaternion_multiply(
                    reference_inverse,
                    pelvis_q_sensor,
                )
            )
            _, _, yaw = quaternion_to_rpy(pelvis_q)
            base_q = yaw_quaternion(yaw)
            pelvis_relative_q = normalize_quaternion(
                quaternion_multiply(
                    quaternion_inverse(base_q),
                    pelvis_q,
                )
            )

            output = FloatingBaseState()
            output.header.stamp = message.header.stamp
            output.header.frame_id = str(
                self.get_parameter("odom_frame_id").value
            )
            safe_set(output, "sequence", int(self._sequence))
            safe_set(output, "epoch", int(self._epoch))

            base_pose = output.base_footprint_pose_in_odom
            base_pose.pose.position.x = 0.0
            base_pose.pose.position.y = 0.0
            base_pose.pose.position.z = 0.0
            copy_quaternion(base_pose.pose.orientation, base_q)
            base_pose.covariance = diagonal_covariance(
                (1.0e6, 1.0e6, 1.0e-4, 1.0e-3, 1.0e-3, 1.0e6)
            )

            pelvis_pose = output.pelvis_pose_in_base_footprint
            pelvis_pose.pose.position.x = 0.0
            pelvis_pose.pose.position.y = 0.0
            pelvis_pose.pose.position.z = float(
                self.get_parameter(
                    "nominal_pelvis_height_m"
                ).value
            )
            copy_quaternion(
                pelvis_pose.pose.orientation,
                pelvis_relative_q,
            )
            pelvis_pose.covariance = diagonal_covariance(
                (1.0e-4, 1.0e-4, 2.5e-3, 1.0e-3, 1.0e-3, 1.0e6)
            )

            twist = output.pelvis_twist_in_pelvis
            twist.twist.linear.x = 0.0
            twist.twist.linear.y = 0.0
            twist.twist.linear.z = 0.0

            if hasattr(message, "pelvis_angular_velocity"):
                angular = message.pelvis_angular_velocity
                if not finite((angular.x, angular.y, angular.z)):
                    raise ValueError(
                        "angular velocity contains nonfinite values"
                    )
                twist.twist.angular = angular

            twist.covariance = diagonal_covariance(
                (1.0e6, 1.0e6, 1.0e6, 1.0e-3, 1.0e-3, 1.0e-2)
            )

            if hasattr(output, "joint_state_stamp"):
                output.joint_state_stamp = (
                    message.joint_stamp
                    if hasattr(message, "joint_stamp")
                    else message.header.stamp
                )

            if hasattr(output, "imu_stamp"):
                output.imu_stamp = (
                    message.imu_stamp
                    if hasattr(message, "imu_stamp")
                    else message.header.stamp
                )

            safe_set(output, "contact_state_present", False)
            safe_set(output, "external_odom_present", False)
            safe_set(
                output,
                "joint_state_age_sec",
                float(getattr(message, "joint_age_sec", source_age)),
            )
            safe_set(
                output,
                "imu_age_sec",
                float(getattr(message, "imu_age_sec", source_age)),
            )
            safe_set(
                output,
                "joint_imu_skew_sec",
                float(getattr(message, "source_skew_sec", 0.0)),
            )
            safe_set(output, "propagation_age_sec", 0.0)
            safe_set(output, "translation_correction_age_sec", 0.0)

            safe_set(
                output,
                "support_mode",
                safe_constant(FloatingBaseState, "SUPPORT_UNKNOWN", 0),
            )
            safe_set(
                output,
                "active_support_anchor",
                safe_constant(FloatingBaseState, "ANCHOR_NONE", 0),
            )
            safe_set(output, "left_contact_confidence", 0.0)
            safe_set(output, "right_contact_confidence", 0.0)
            safe_set(output, "support_constraint_active", False)
            safe_set(output, "slip_suspected", False)
            safe_set(output, "external_aiding_active", False)

            safe_set(output, "orientation_valid", True)
            safe_set(output, "heading_valid", True)
            safe_set(output, "angular_velocity_valid", True)
            safe_set(output, "linear_velocity_valid", False)
            safe_set(output, "position_valid", False)
            safe_set(output, "height_valid", True)
            safe_set(output, "support_valid", False)
            safe_set(output, "timing_valid", True)
            safe_set(output, "complete_state_valid", False)

            safe_set(
                output,
                "estimator_mode",
                safe_constant(FloatingBaseState, "MODE_DEGRADED", 3),
            )
            safe_set(
                output,
                "status_code",
                safe_constant(
                    FloatingBaseState,
                    "STATUS_NO_TRANSLATION_AIDING",
                    6,
                ),
            )
            safe_set(
                output,
                "status_reason",
                (
                    "orientation and nominal pelvis height valid; "
                    "planar position and linear velocity intentionally "
                    "invalid because no translational aiding is configured"
                ),
            )

        except (ValueError, AttributeError) as error:
            self._rejected += 1
            self._last_reason = f"REJECTED: {error}"
            return

        self._publisher.publish(output)
        self._published += 1
        self._sequence = (self._sequence + 1) & 0xFFFFFFFFFFFFFFFF
        self._last_stamp_ns = stamp_ns
        self._last_reason = "DEGRADED_VALID"

    def _publish_diagnostics(self) -> None:
        """Report the intentionally degraded observability state."""

        level = (
            DiagnosticStatus.WARN
            if self._last_reason in {
                "DEGRADED_VALID",
                "WAITING_FOR_INPUT",
            }
            else DiagnosticStatus.ERROR
        )

        self._diagnostics_publisher.publish(
            diagnostic_array(
                stamp=self.get_clock().now().to_msg(),
                name="layer03/floating_base_estimator",
                level=level,
                message=self._last_reason,
                values={
                    "published": self._published,
                    "rejected": self._rejected,
                    "epoch": self._epoch,
                    "translation_aiding": "none",
                },
            )
        )


def main(args=None) -> None:
    """Run the conservative non-circular estimator."""

    rclpy.init(args=args)
    spin_node(HumanoidFloatingBaseEstimator())


if __name__ == "__main__":
    main()
