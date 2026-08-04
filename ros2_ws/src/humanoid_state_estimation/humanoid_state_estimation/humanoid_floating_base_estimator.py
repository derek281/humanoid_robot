#!/usr/bin/env python3
"""Minimal orientation-only humanoid floating-base estimator.

This compact Layer 03-03 implementation consumes the canonical synchronized
HumanoidState message and produces the existing FloatingBaseState contract.

Implemented in this section:
- synchronized-state contract validation;
- timestamp and sequence continuity checks;
- pelvis quaternion validation and normalization;
- pelvis angular-velocity validation;
- orientation-only FloatingBaseState publication;
- explicit degraded validity when translation is not observed.

Not implemented in this section:
- support-foot anchoring;
- contact estimation;
- floating-base translation;
- linear-velocity estimation;
- odometry publication;
- TF publication;
- actuator commands.

The node has no actuator authority.
"""

from __future__ import annotations

from math import isfinite, sqrt
from typing import Optional, Sequence, Tuple

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)

from humanoid_control_msgs.msg import (
    FloatingBaseState,
    HumanoidState,
)


QuaternionTuple = Tuple[
    float,
    float,
    float,
    float,
]


class HumanoidFloatingBaseEstimator(Node):
    """Validate synchronized state and publish orientation-only root state."""

    def __init__(self) -> None:
        super().__init__(
            "humanoid_floating_base_estimator"
        )

        self.declare_parameter(
            "synchronized_state_topic",
            "/humanoid/state/synchronized",
        )

        self.declare_parameter(
            "floating_base_state_topic",
            "/humanoid/state/floating_base",
        )

        self.declare_parameter(
            "odom_frame_id",
            "odom",
        )

        self.declare_parameter(
            "base_footprint_frame_id",
            "base_footprint",
        )

        self.declare_parameter(
            "pelvis_frame_id",
            "pelvis_link",
        )

        self.declare_parameter(
            "expected_joint_count",
            25,
        )

        self.declare_parameter(
            "nominal_pelvis_height_m",
            0.0,
        )

        self.declare_parameter(
            "max_joint_state_age_sec",
            0.100,
        )

        self.declare_parameter(
            "max_imu_age_sec",
            0.100,
        )

        self.declare_parameter(
            "max_joint_imu_skew_sec",
            0.050,
        )

        self.declare_parameter(
            "quaternion_minimum_norm",
            0.000001,
        )

        self.declare_parameter(
            "max_quaternion_norm_error",
            0.200,
        )

        self.synchronized_state_topic = str(
            self.get_parameter(
                "synchronized_state_topic"
            ).value
        )

        self.floating_base_state_topic = str(
            self.get_parameter(
                "floating_base_state_topic"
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

        self.pelvis_frame_id = str(
            self.get_parameter(
                "pelvis_frame_id"
            ).value
        )

        self.expected_joint_count = int(
            self.get_parameter(
                "expected_joint_count"
            ).value
        )

        self.nominal_pelvis_height_m = float(
            self.get_parameter(
                "nominal_pelvis_height_m"
            ).value
        )

        self.max_joint_state_age_sec = float(
            self.get_parameter(
                "max_joint_state_age_sec"
            ).value
        )

        self.max_imu_age_sec = float(
            self.get_parameter(
                "max_imu_age_sec"
            ).value
        )

        self.max_joint_imu_skew_sec = float(
            self.get_parameter(
                "max_joint_imu_skew_sec"
            ).value
        )

        self.quaternion_minimum_norm = float(
            self.get_parameter(
                "quaternion_minimum_norm"
            ).value
        )

        self.max_quaternion_norm_error = float(
            self.get_parameter(
                "max_quaternion_norm_error"
            ).value
        )

        self._validate_configuration()

        self.output_sequence = 0
        self.epoch = 0

        self.received_count = 0
        self.published_count = 0
        self.rejected_count = 0

        self.last_source_sequence: Optional[
            int
        ] = None

        self.last_source_stamp_ns: Optional[
            int
        ] = None

        input_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )

        output_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.state_publisher = self.create_publisher(
            FloatingBaseState,
            self.floating_base_state_topic,
            output_qos,
        )

        self.state_subscription = self.create_subscription(
            HumanoidState,
            self.synchronized_state_topic,
            self._state_callback,
            input_qos,
        )

        self.get_logger().info(
            "HUMANOID_FLOATING_BASE_ESTIMATOR STARTED: "
            f"input={self.synchronized_state_topic} "
            f"output={self.floating_base_state_topic} "
            f"odom_frame={self.odom_frame_id} "
            f"base_footprint_frame="
            f"{self.base_footprint_frame_id} "
            f"pelvis_frame={self.pelvis_frame_id} "
            "mode=orientation_only_degraded"
        )

    def _validate_configuration(self) -> None:
        """Reject invalid startup configuration."""

        for parameter_name, value in (
            (
                "synchronized_state_topic",
                self.synchronized_state_topic,
            ),
            (
                "floating_base_state_topic",
                self.floating_base_state_topic,
            ),
            (
                "odom_frame_id",
                self.odom_frame_id,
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
                    f"{parameter_name} must not be empty."
                )

        if self.expected_joint_count <= 0:
            raise ValueError(
                "expected_joint_count must be positive."
            )

        for parameter_name, value in (
            (
                "nominal_pelvis_height_m",
                self.nominal_pelvis_height_m,
            ),
            (
                "max_joint_state_age_sec",
                self.max_joint_state_age_sec,
            ),
            (
                "max_imu_age_sec",
                self.max_imu_age_sec,
            ),
            (
                "max_joint_imu_skew_sec",
                self.max_joint_imu_skew_sec,
            ),
            (
                "quaternion_minimum_norm",
                self.quaternion_minimum_norm,
            ),
            (
                "max_quaternion_norm_error",
                self.max_quaternion_norm_error,
            ),
        ):
            if not isfinite(value):
                raise ValueError(
                    f"{parameter_name} must be finite."
                )

        if self.max_joint_state_age_sec <= 0.0:
            raise ValueError(
                "max_joint_state_age_sec must be positive."
            )

        if self.max_imu_age_sec <= 0.0:
            raise ValueError(
                "max_imu_age_sec must be positive."
            )

        if self.max_joint_imu_skew_sec <= 0.0:
            raise ValueError(
                "max_joint_imu_skew_sec must be positive."
            )

        if self.quaternion_minimum_norm <= 0.0:
            raise ValueError(
                "quaternion_minimum_norm must be positive."
            )

        if self.max_quaternion_norm_error < 0.0:
            raise ValueError(
                "max_quaternion_norm_error must not be negative."
            )

    @staticmethod
    def _stamp_to_nanoseconds(stamp) -> int:
        """Convert one ROS timestamp to integer nanoseconds."""

        return (
            int(stamp.sec) * 1_000_000_000
            + int(stamp.nanosec)
        )

    @staticmethod
    def _copy_time(
        destination,
        source,
    ) -> None:
        """Copy one ROS timestamp without replacing its acquisition time."""

        destination.sec = int(
            source.sec
        )

        destination.nanosec = int(
            source.nanosec
        )

    @staticmethod
    def _all_finite(
        values: Sequence[float],
    ) -> bool:
        """Return true only when every numeric value is finite."""

        return all(
            isfinite(
                float(value)
            )
            for value in values
        )

    @staticmethod
    def _set_covariance_diagonal(
        covariance,
        diagonal: Sequence[float],
    ) -> None:
        """Set a six-by-six covariance matrix from six diagonal values."""

        if len(diagonal) != 6:
            raise ValueError(
                "Covariance diagonal must contain six values."
            )

        for index in range(36):
            covariance[index] = 0.0

        for index, value in enumerate(
            diagonal
        ):
            covariance[
                index * 6 + index
            ] = float(value)

    def _reject(
        self,
        reason: str,
    ) -> None:
        """Record and rate-limit an input rejection."""

        self.rejected_count += 1

        if (
            self.rejected_count == 1
            or self.rejected_count % 100 == 0
        ):
            self.get_logger().warning(
                "Rejected HumanoidState: "
                f"{reason}; "
                f"received={self.received_count} "
                f"rejected={self.rejected_count} "
                f"published={self.published_count}"
            )

    def _normalize_orientation(
        self,
        message: HumanoidState,
    ) -> Tuple[
        Optional[QuaternionTuple],
        str,
    ]:
        """Validate and normalize the pelvis orientation quaternion."""

        quaternion = message.pelvis_orientation

        components = (
            float(quaternion.x),
            float(quaternion.y),
            float(quaternion.z),
            float(quaternion.w),
        )

        if not self._all_finite(
            components
        ):
            return (
                None,
                "pelvis orientation is not finite",
            )

        norm = sqrt(
            components[0] * components[0]
            + components[1] * components[1]
            + components[2] * components[2]
            + components[3] * components[3]
        )

        if norm < self.quaternion_minimum_norm:
            return (
                None,
                "pelvis orientation norm is too small",
            )

        norm_error = abs(
            norm - 1.0
        )

        if (
            norm_error
            > self.max_quaternion_norm_error
        ):
            return (
                None,
                "pelvis orientation norm error "
                f"{norm_error:.9f} exceeds "
                f"{self.max_quaternion_norm_error:.9f}",
            )

        inverse_norm = 1.0 / norm

        return (
            (
                components[0] * inverse_norm,
                components[1] * inverse_norm,
                components[2] * inverse_norm,
                components[3] * inverse_norm,
            ),
            "",
        )

    def _validate_state(
        self,
        message: HumanoidState,
    ) -> Tuple[
        Optional[QuaternionTuple],
        int,
        str,
    ]:
        """Validate one complete synchronized state."""

        if not bool(
            message.synchronized
        ):
            return (
                None,
                0,
                "synchronized flag is false",
            )

        if not bool(
            message.joint_state_valid
        ):
            return (
                None,
                0,
                "joint_state_valid flag is false",
            )

        if not bool(
            message.imu_valid
        ):
            return (
                None,
                0,
                "imu_valid flag is false",
            )

        joint_count = len(
            message.joint_names
        )

        if joint_count != self.expected_joint_count:
            return (
                None,
                0,
                "joint count "
                f"{joint_count} does not equal "
                f"{self.expected_joint_count}",
            )

        if len(
            message.position
        ) != self.expected_joint_count:
            return (
                None,
                0,
                "position array length is invalid",
            )

        if len(
            message.velocity
        ) != self.expected_joint_count:
            return (
                None,
                0,
                "velocity array length is invalid",
            )

        if not self._all_finite(
            message.position
        ):
            return (
                None,
                0,
                "joint position contains a non-finite value",
            )

        if not self._all_finite(
            message.velocity
        ):
            return (
                None,
                0,
                "joint velocity contains a non-finite value",
            )

        if bool(
            message.effort_valid
        ):
            if len(
                message.effort
            ) != self.expected_joint_count:
                return (
                    None,
                    0,
                    "declared-valid effort array length is invalid",
                )

            if not self._all_finite(
                message.effort
            ):
                return (
                    None,
                    0,
                    "declared-valid effort contains "
                    "a non-finite value",
                )

        joint_age_sec = float(
            message.joint_age_sec
        )

        imu_age_sec = float(
            message.imu_age_sec
        )

        source_skew_sec = float(
            message.source_skew_sec
        )

        if (
            not isfinite(
                joint_age_sec
            )
            or joint_age_sec < 0.0
            or joint_age_sec
            > self.max_joint_state_age_sec
        ):
            return (
                None,
                0,
                "joint-state age is invalid: "
                f"{joint_age_sec:.9f}",
            )

        if (
            not isfinite(
                imu_age_sec
            )
            or imu_age_sec < 0.0
            or imu_age_sec
            > self.max_imu_age_sec
        ):
            return (
                None,
                0,
                "IMU age is invalid: "
                f"{imu_age_sec:.9f}",
            )

        if (
            not isfinite(
                source_skew_sec
            )
            or source_skew_sec < 0.0
            or source_skew_sec
            > self.max_joint_imu_skew_sec
        ):
            return (
                None,
                0,
                "joint/IMU skew is invalid: "
                f"{source_skew_sec:.9f}",
            )

        source_stamp_ns = (
            self._stamp_to_nanoseconds(
                message.header.stamp
            )
        )

        if source_stamp_ns <= 0:
            return (
                None,
                0,
                "header timestamp is zero or invalid",
            )

        if (
            self.last_source_stamp_ns is not None
            and source_stamp_ns
            <= self.last_source_stamp_ns
        ):
            return (
                None,
                0,
                "header timestamp did not advance",
            )

        source_sequence = int(
            message.sequence
        )

        if (
            self.last_source_sequence is not None
            and source_sequence
            <= self.last_source_sequence
        ):
            return (
                None,
                0,
                "source sequence did not advance",
            )

        orientation, orientation_error = (
            self._normalize_orientation(
                message
            )
        )

        if orientation is None:
            return (
                None,
                0,
                orientation_error,
            )

        angular_velocity = (
            float(
                message.pelvis_angular_velocity.x
            ),
            float(
                message.pelvis_angular_velocity.y
            ),
            float(
                message.pelvis_angular_velocity.z
            ),
        )

        if not self._all_finite(
            angular_velocity
        ):
            return (
                None,
                0,
                "pelvis angular velocity is not finite",
            )

        return (
            orientation,
            source_stamp_ns,
            "",
        )

    def _build_output(
        self,
        message: HumanoidState,
        orientation: QuaternionTuple,
    ) -> FloatingBaseState:
        """Build one complete but explicitly degraded floating-base state."""

        output = FloatingBaseState()

        self._copy_time(
            output.header.stamp,
            message.header.stamp,
        )

        output.header.frame_id = (
            self.odom_frame_id
        )

        output.sequence = int(
            self.output_sequence
        )

        output.epoch = int(
            self.epoch
        )

        base_pose = (
            output
            .base_footprint_pose_in_odom
            .pose
        )

        base_pose.position.x = 0.0
        base_pose.position.y = 0.0
        base_pose.position.z = 0.0

        base_pose.orientation.x = 0.0
        base_pose.orientation.y = 0.0
        base_pose.orientation.z = 0.0
        base_pose.orientation.w = 1.0

        self._set_covariance_diagonal(
            output
            .base_footprint_pose_in_odom
            .covariance,
            (
                1.0e6,
                1.0e6,
                1.0e6,
                1.0e6,
                1.0e6,
                1.0e6,
            ),
        )

        pelvis_pose = (
            output
            .pelvis_pose_in_base_footprint
            .pose
        )

        pelvis_pose.position.x = 0.0
        pelvis_pose.position.y = 0.0
        pelvis_pose.position.z = (
            self.nominal_pelvis_height_m
        )

        pelvis_pose.orientation.x = (
            orientation[0]
        )

        pelvis_pose.orientation.y = (
            orientation[1]
        )

        pelvis_pose.orientation.z = (
            orientation[2]
        )

        pelvis_pose.orientation.w = (
            orientation[3]
        )

        self._set_covariance_diagonal(
            output
            .pelvis_pose_in_base_footprint
            .covariance,
            (
                1.0e6,
                1.0e6,
                1.0e6,
                0.02,
                0.02,
                1.0e6,
            ),
        )

        pelvis_twist = (
            output
            .pelvis_twist_in_pelvis
            .twist
        )

        pelvis_twist.linear.x = 0.0
        pelvis_twist.linear.y = 0.0
        pelvis_twist.linear.z = 0.0

        pelvis_twist.angular.x = float(
            message.pelvis_angular_velocity.x
        )

        pelvis_twist.angular.y = float(
            message.pelvis_angular_velocity.y
        )

        pelvis_twist.angular.z = float(
            message.pelvis_angular_velocity.z
        )

        self._set_covariance_diagonal(
            output
            .pelvis_twist_in_pelvis
            .covariance,
            (
                1.0e6,
                1.0e6,
                1.0e6,
                0.02,
                0.02,
                0.02,
            ),
        )

        self._copy_time(
            output.joint_state_stamp,
            message.joint_stamp,
        )

        self._copy_time(
            output.imu_stamp,
            message.imu_stamp,
        )

        output.contact_state_present = False
        output.external_odom_present = False

        output.joint_state_age_sec = float(
            message.joint_age_sec
        )

        output.imu_age_sec = float(
            message.imu_age_sec
        )

        output.contact_state_age_sec = 0.0
        output.external_odom_age_sec = 0.0

        output.joint_imu_skew_sec = float(
            message.source_skew_sec
        )

        output.propagation_age_sec = 0.0
        output.translation_correction_age_sec = 0.0

        output.support_mode = (
            FloatingBaseState.SUPPORT_UNKNOWN
        )

        output.active_support_anchor = (
            FloatingBaseState.ANCHOR_NONE
        )

        output.left_contact_confidence = 0.0
        output.right_contact_confidence = 0.0

        output.support_constraint_active = False
        output.slip_suspected = False
        output.external_aiding_active = False

        output.orientation_valid = True
        output.heading_valid = False
        output.angular_velocity_valid = True

        output.linear_velocity_valid = False
        output.position_valid = False
        output.height_valid = False
        output.support_valid = False

        output.timing_valid = True
        output.complete_state_valid = False

        output.estimator_mode = (
            FloatingBaseState.MODE_DEGRADED
        )

        output.status_code = (
            FloatingBaseState
            .STATUS_NO_TRANSLATION_AIDING
        )

        output.status_reason = (
            "orientation valid; "
            "translation aiding not implemented"
        )

        return output

    def _state_callback(
        self,
        message: HumanoidState,
    ) -> None:
        """Validate and process one synchronized state."""

        self.received_count += 1

        (
            orientation,
            source_stamp_ns,
            rejection_reason,
        ) = self._validate_state(
            message
        )

        if orientation is None:
            self._reject(
                rejection_reason
            )
            return

        output = self._build_output(
            message,
            orientation,
        )

        self.state_publisher.publish(
            output
        )

        self.last_source_stamp_ns = (
            source_stamp_ns
        )

        self.last_source_sequence = int(
            message.sequence
        )

        self.output_sequence += 1
        self.published_count += 1

        if self.published_count == 1:
            self.get_logger().info(
                "Published first FloatingBaseState: "
                "orientation_valid=true "
                "position_valid=false "
                "mode=DEGRADED "
                "status=NO_TRANSLATION_AIDING"
            )

        elif self.published_count % 500 == 0:
            self.get_logger().info(
                "HUMANOID_FLOATING_BASE_ESTIMATOR STATUS: "
                f"received={self.received_count} "
                f"published={self.published_count} "
                f"rejected={self.rejected_count} "
                f"last_source_sequence="
                f"{self.last_source_sequence}"
            )


def main(
    args: Optional[list[str]] = None,
) -> None:
    """Run the minimal floating-base estimator."""

    rclpy.init(
        args=args
    )

    node: Optional[
        HumanoidFloatingBaseEstimator
    ] = None

    try:
        node = (
            HumanoidFloatingBaseEstimator()
        )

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
                "floating-base estimator"
            )

            node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()