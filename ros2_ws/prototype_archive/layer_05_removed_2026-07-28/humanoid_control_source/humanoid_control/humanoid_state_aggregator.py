#!/usr/bin/env python3
"""
Aggregate the ASIMO v1 joint state and pelvis IMU into one validated state.

Inputs:
- /joint_states
- /pelvis_imu_broadcaster/imu

Output:
- /humanoid/state/synchronized

Important assumptions:
- The robot has exactly 25 required logical joints.
- Incoming joint values are reordered by joint name.
- Foot F/T data is never used as controller feedback.
- MuJoCo F/T sensors may exist only for separate diagnostics.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from diagnostic_msgs.msg import DiagnosticStatus
from diagnostic_msgs.msg import KeyValue
from humanoid_control_msgs.msg import HumanoidState
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu
from sensor_msgs.msg import JointState


CANONICAL_JOINTS = (
    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",
    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",
    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
    "left_wrist_yaw_joint",
    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",
    "right_wrist_yaw_joint",
    "waist_yaw_joint",
    "neck_yaw_joint",
    "neck_pitch_joint",
)


@dataclass(frozen=True)
class JointSnapshot:
    """Validated joint values in canonical ASIMO v1 order."""

    stamp_ns: int
    position: tuple[float, ...]
    velocity: tuple[float, ...]
    effort: tuple[float, ...]
    effort_valid: bool


@dataclass(frozen=True)
class ImuSnapshot:
    """Validated pelvis IMU values."""

    stamp_ns: int
    quaternion: tuple[float, float, float, float]
    angular_velocity: tuple[float, float, float]
    linear_acceleration: tuple[float, float, float]


def all_finite(values: Sequence[float]) -> bool:
    """Return true only when every supplied number is finite."""
    return all(math.isfinite(float(value)) for value in values)


def stamp_to_ns(stamp: object) -> int:
    """Convert builtin_interfaces/Time into integer nanoseconds."""
    return int(stamp.sec) * 1_000_000_000 + int(stamp.nanosec)


class HumanoidStateAggregator(Node):
    """Publish complete synchronized joint and pelvis-IMU snapshots."""

    def __init__(self) -> None:
        super().__init__("humanoid_state_aggregator")

        # Topic parameters.
        self.declare_parameter("joint_topic", "/joint_states")
        self.declare_parameter(
            "imu_topic",
            "/pelvis_imu_broadcaster/imu",
        )
        self.declare_parameter(
            "output_topic",
            "/humanoid/state/synchronized",
        )
        self.declare_parameter("output_frame_id", "pelvis")

        # Timing and validation parameters.
        self.declare_parameter("publish_rate_hz", 200.0)
        self.declare_parameter("diagnostic_rate_hz", 10.0)
        self.declare_parameter("max_joint_age_sec", 0.100)
        self.declare_parameter("max_imu_age_sec", 0.100)
        self.declare_parameter("max_source_skew_sec", 0.050)
        self.declare_parameter("future_stamp_tolerance_sec", 0.010)

        # A backward jump larger than this value identifies a new
        # simulation-time epoch created by reset_world.
        self.declare_parameter("time_reset_threshold_sec", 0.500)

        self.declare_parameter("require_velocity", True)
        self.declare_parameter("allow_zero_header_stamp", True)
        self.declare_parameter("max_quaternion_norm_error", 0.20)

        self._joint_topic = str(
            self.get_parameter("joint_topic").value
        )
        self._imu_topic = str(
            self.get_parameter("imu_topic").value
        )
        self._output_topic = str(
            self.get_parameter("output_topic").value
        )
        self._output_frame_id = str(
            self.get_parameter("output_frame_id").value
        )

        self._publish_rate_hz = float(
            self.get_parameter("publish_rate_hz").value
        )
        self._diagnostic_rate_hz = float(
            self.get_parameter("diagnostic_rate_hz").value
        )
        self._max_joint_age_sec = float(
            self.get_parameter("max_joint_age_sec").value
        )
        self._max_imu_age_sec = float(
            self.get_parameter("max_imu_age_sec").value
        )
        self._max_source_skew_sec = float(
            self.get_parameter("max_source_skew_sec").value
        )
        self._future_stamp_tolerance_sec = float(
            self.get_parameter("future_stamp_tolerance_sec").value
        )

        self._time_reset_threshold_sec = float(
            self.get_parameter("time_reset_threshold_sec").value
        )

        self._require_velocity = bool(
            self.get_parameter("require_velocity").value
        )
        self._allow_zero_header_stamp = bool(
            self.get_parameter("allow_zero_header_stamp").value
        )
        self._max_quaternion_norm_error = float(
            self.get_parameter("max_quaternion_norm_error").value
        )

        if self._publish_rate_hz <= 0.0:
            raise ValueError("publish_rate_hz must be greater than zero")

        if self._diagnostic_rate_hz <= 0.0:
            raise ValueError("diagnostic_rate_hz must be greater than zero")

        if self._time_reset_threshold_sec <= 0.0:
            raise ValueError(
                "time_reset_threshold_sec must be greater than zero"
            )

        self._joint_snapshot: JointSnapshot | None = None
        self._imu_snapshot: ImuSnapshot | None = None

        self._joint_error = "waiting for /joint_states"
        self._imu_error = "waiting for pelvis IMU"

        self._sequence = 0
        self._last_diagnostic_ns = 0

        # Timestamp ownership for callback-driven publication.
        self._last_published_joint_stamp_ns: int | None = None
        self._last_published_imu_stamp_ns: int | None = None

        # Diagnostic counters. Suppressed samples are not published.
        self._suppressed_duplicate_count = 0
        self._suppressed_out_of_order_count = 0
        self._time_epoch_reset_count = 0

        self.create_subscription(
            JointState,
            self._joint_topic,
            self._joint_callback,
            qos_profile_sensor_data,
        )

        self.create_subscription(
            Imu,
            self._imu_topic,
            self._imu_callback,
            qos_profile_sensor_data,
        )

        self._state_publisher = self.create_publisher(
            HumanoidState,
            self._output_topic,
            10,
        )

        self._diagnostic_publisher = self.create_publisher(
            DiagnosticArray,
            "/diagnostics",
            10,
        )

        # Publication is callback-driven rather than timer-driven.
        #
        # The old timer could publish the same cached joint/IMU pair more
        # than once and could remain scheduled in an old simulation-time
        # epoch after reset_world.

        self.get_logger().info(
            "Started ASIMO v1 state aggregator: "
            "25 joints, joint + pelvis IMU only, no F/T feedback."
        )

    def _resolve_stamp(self, message_stamp: object, receipt_ns: int) -> int | None:
        """Use the source stamp, or receipt time when zero stamps are allowed."""
        source_ns = stamp_to_ns(message_stamp)

        if source_ns != 0:
            return source_ns

        if self._allow_zero_header_stamp:
            return receipt_ns

        return None

    def _joint_callback(self, message: JointState) -> None:
        """Validate and cache one complete JointState message."""
        receipt_ns = self.get_clock().now().nanoseconds

        if not message.name:
            self._joint_error = "JointState name array is empty"
            return

        if len(set(message.name)) != len(message.name):
            self._joint_error = "JointState contains duplicate joint names"
            return

        if len(message.position) != len(message.name):
            self._joint_error = (
                "JointState position length does not match name length"
            )
            return

        if self._require_velocity:
            if len(message.velocity) != len(message.name):
                self._joint_error = (
                    "JointState velocity length does not match name length"
                )
                return
        elif message.velocity and len(message.velocity) != len(message.name):
            self._joint_error = "JointState contains a partial velocity array"
            return

        if message.effort and len(message.effort) != len(message.name):
            self._joint_error = "JointState contains a partial effort array"
            return

        index_by_name = {
            name: index
            for index, name in enumerate(message.name)
        }

        missing_joints = [
            name
            for name in CANONICAL_JOINTS
            if name not in index_by_name
        ]

        if missing_joints:
            self._joint_error = (
                "Missing required joints: "
                + ", ".join(missing_joints)
            )
            return

        position = tuple(
            float(message.position[index_by_name[name]])
            for name in CANONICAL_JOINTS
        )

        velocity = tuple(
            float(message.velocity[index_by_name[name]])
            for name in CANONICAL_JOINTS
        )

        if not all_finite(position):
            self._joint_error = "JointState contains invalid position data"
            return

        if not all_finite(velocity):
            self._joint_error = "JointState contains invalid velocity data"
            return

        effort_valid = len(message.effort) == len(message.name)

        if effort_valid:
            effort_values = tuple(
                float(message.effort[index_by_name[name]])
                for name in CANONICAL_JOINTS
            )

            # Invalid effort does not invalidate position and velocity.
            if not all_finite(effort_values):
                effort_valid = False
                effort_values = tuple(
                    math.nan for _ in CANONICAL_JOINTS
                )
        else:
            effort_values = tuple(
                math.nan for _ in CANONICAL_JOINTS
            )

        source_ns = self._resolve_stamp(
            message.header.stamp,
            receipt_ns,
        )

        if source_ns is None:
            self._joint_error = "JointState header stamp is zero"
            return

        self._joint_snapshot = JointSnapshot(
            stamp_ns=source_ns,
            position=position,
            velocity=velocity,
            effort=effort_values,
            effort_valid=effort_valid,
        )

        self._joint_error = ""

        # Attempt publication from either input callback. The publication
        # gate requires both source timestamps to have advanced.
        self._publish_state()

    def _imu_callback(self, message: Imu) -> None:
        """Validate, normalize, and cache one pelvis IMU message."""
        receipt_ns = self.get_clock().now().nanoseconds

        quaternion = (
            float(message.orientation.x),
            float(message.orientation.y),
            float(message.orientation.z),
            float(message.orientation.w),
        )

        angular_velocity = (
            float(message.angular_velocity.x),
            float(message.angular_velocity.y),
            float(message.angular_velocity.z),
        )

        linear_acceleration = (
            float(message.linear_acceleration.x),
            float(message.linear_acceleration.y),
            float(message.linear_acceleration.z),
        )

        if not all_finite(quaternion):
            self._imu_error = "IMU quaternion contains invalid values"
            return

        if not all_finite(angular_velocity):
            self._imu_error = "IMU angular velocity contains invalid values"
            return

        if not all_finite(linear_acceleration):
            self._imu_error = "IMU acceleration contains invalid values"
            return

        quaternion_norm = math.sqrt(
            sum(value * value for value in quaternion)
        )

        if quaternion_norm <= 1.0e-9:
            self._imu_error = "IMU quaternion norm is zero"
            return

        if (
            abs(quaternion_norm - 1.0)
            > self._max_quaternion_norm_error
        ):
            self._imu_error = (
                "IMU quaternion norm is outside tolerance: "
                f"{quaternion_norm:.6f}"
            )
            return

        normalized_quaternion = tuple(
            value / quaternion_norm
            for value in quaternion
        )

        source_ns = self._resolve_stamp(
            message.header.stamp,
            receipt_ns,
        )

        if source_ns is None:
            self._imu_error = "IMU header stamp is zero"
            return

        self._imu_snapshot = ImuSnapshot(
            stamp_ns=source_ns,
            quaternion=normalized_quaternion,
            angular_velocity=angular_velocity,
            linear_acceleration=linear_acceleration,
        )

        self._imu_error = ""

        # Attempt publication from either input callback. The publication
        # gate requires both source timestamps to have advanced.
        self._publish_state()

    def _publish_state(self) -> None:
        """Publish only when joint and IMU data are complete and synchronized."""
        now_ns = self.get_clock().now().nanoseconds

        if self._joint_snapshot is None:
            self._publish_diagnostic(
                now_ns,
                DiagnosticStatus.WARN,
                self._joint_error,
            )
            return

        if self._imu_snapshot is None:
            self._publish_diagnostic(
                now_ns,
                DiagnosticStatus.WARN,
                self._imu_error,
            )
            return

        joint_age_sec = (
            now_ns - self._joint_snapshot.stamp_ns
        ) / 1_000_000_000.0

        imu_age_sec = (
            now_ns - self._imu_snapshot.stamp_ns
        ) / 1_000_000_000.0

        source_skew_sec = abs(
            self._joint_snapshot.stamp_ns
            - self._imu_snapshot.stamp_ns
        ) / 1_000_000_000.0

        if joint_age_sec < -self._future_stamp_tolerance_sec:
            self._publish_diagnostic(
                now_ns,
                DiagnosticStatus.ERROR,
                "JointState timestamp is in the future",
            )
            return

        if imu_age_sec < -self._future_stamp_tolerance_sec:
            self._publish_diagnostic(
                now_ns,
                DiagnosticStatus.ERROR,
                "IMU timestamp is in the future",
            )
            return

        if joint_age_sec > self._max_joint_age_sec:
            self._publish_diagnostic(
                now_ns,
                DiagnosticStatus.WARN,
                f"JointState is stale: {joint_age_sec:.6f} s",
            )
            return

        if imu_age_sec > self._max_imu_age_sec:
            self._publish_diagnostic(
                now_ns,
                DiagnosticStatus.WARN,
                f"IMU is stale: {imu_age_sec:.6f} s",
            )
            return

        if source_skew_sec > self._max_source_skew_sec:
            self._publish_diagnostic(
                now_ns,
                DiagnosticStatus.WARN,
                f"Joint/IMU skew too large: {source_skew_sec:.6f} s",
            )
            return

        current_joint_stamp_ns = int(
            self._joint_snapshot.stamp_ns
        )

        current_imu_stamp_ns = int(
            self._imu_snapshot.stamp_ns
        )

        reset_threshold_ns = int(
            self._time_reset_threshold_sec
            * 1_000_000_000.0
        )

        # Detect reset_world only when BOTH independent sources moved
        # substantially backward. A small backward movement on one input
        # remains an out-of-order sample and is suppressed.
        if (
            self._last_published_joint_stamp_ns is not None
            and self._last_published_imu_stamp_ns is not None
        ):
            joint_epoch_reset = (
                current_joint_stamp_ns
                + reset_threshold_ns
                < self._last_published_joint_stamp_ns
            )

            imu_epoch_reset = (
                current_imu_stamp_ns
                + reset_threshold_ns
                < self._last_published_imu_stamp_ns
            )

            if joint_epoch_reset and imu_epoch_reset:
                self._last_published_joint_stamp_ns = None
                self._last_published_imu_stamp_ns = None
                self._time_epoch_reset_count += 1

        # Publish only a genuinely new synchronized pair. This prevents:
        # - repeated publication of cached snapshots;
        # - repeated IMU source stamps when only joints changed;
        # - repeated joint source stamps when only IMU changed;
        # - small out-of-order callback arrivals.
        if (
            self._last_published_joint_stamp_ns is not None
            and self._last_published_imu_stamp_ns is not None
        ):
            joint_advanced = (
                current_joint_stamp_ns
                > self._last_published_joint_stamp_ns
            )

            imu_advanced = (
                current_imu_stamp_ns
                > self._last_published_imu_stamp_ns
            )

            if not joint_advanced or not imu_advanced:
                duplicate_present = bool(
                    current_joint_stamp_ns
                    == self._last_published_joint_stamp_ns
                    or current_imu_stamp_ns
                    == self._last_published_imu_stamp_ns
                )

                if duplicate_present:
                    self._suppressed_duplicate_count += 1
                else:
                    self._suppressed_out_of_order_count += 1

                return

        self._sequence += 1

        message = HumanoidState()

        common_stamp_ns = max(
            current_joint_stamp_ns,
            current_imu_stamp_ns,
        )

        message.header.stamp.sec = int(
            common_stamp_ns // 1_000_000_000
        )
        message.header.stamp.nanosec = int(
            common_stamp_ns % 1_000_000_000
        )
        message.header.frame_id = self._output_frame_id

        message.sequence = self._sequence

        message.joint_stamp.sec = int(
            self._joint_snapshot.stamp_ns // 1_000_000_000
        )
        message.joint_stamp.nanosec = int(
            self._joint_snapshot.stamp_ns % 1_000_000_000
        )

        message.imu_stamp.sec = int(
            self._imu_snapshot.stamp_ns // 1_000_000_000
        )
        message.imu_stamp.nanosec = int(
            self._imu_snapshot.stamp_ns % 1_000_000_000
        )

        message.joint_age_sec = max(0.0, joint_age_sec)
        message.imu_age_sec = max(0.0, imu_age_sec)
        message.source_skew_sec = source_skew_sec

        message.joint_names = list(CANONICAL_JOINTS)
        message.position = list(self._joint_snapshot.position)
        message.velocity = list(self._joint_snapshot.velocity)
        message.effort = list(self._joint_snapshot.effort)
        message.effort_valid = self._joint_snapshot.effort_valid

        message.pelvis_orientation.x = (
            self._imu_snapshot.quaternion[0]
        )
        message.pelvis_orientation.y = (
            self._imu_snapshot.quaternion[1]
        )
        message.pelvis_orientation.z = (
            self._imu_snapshot.quaternion[2]
        )
        message.pelvis_orientation.w = (
            self._imu_snapshot.quaternion[3]
        )

        message.pelvis_angular_velocity.x = (
            self._imu_snapshot.angular_velocity[0]
        )
        message.pelvis_angular_velocity.y = (
            self._imu_snapshot.angular_velocity[1]
        )
        message.pelvis_angular_velocity.z = (
            self._imu_snapshot.angular_velocity[2]
        )

        message.pelvis_linear_acceleration.x = (
            self._imu_snapshot.linear_acceleration[0]
        )
        message.pelvis_linear_acceleration.y = (
            self._imu_snapshot.linear_acceleration[1]
        )
        message.pelvis_linear_acceleration.z = (
            self._imu_snapshot.linear_acceleration[2]
        )

        message.joint_state_valid = True
        message.imu_valid = True
        message.synchronized = True

        self._state_publisher.publish(message)

        self._last_published_joint_stamp_ns = (
            current_joint_stamp_ns
        )

        self._last_published_imu_stamp_ns = (
            current_imu_stamp_ns
        )

        self._publish_diagnostic(
            now_ns,
            DiagnosticStatus.OK,
            "Joint and pelvis IMU state synchronized",
            joint_age_sec,
            imu_age_sec,
            source_skew_sec,
        )

    def _publish_diagnostic(
        self,
        now_ns: int,
        level: int,
        status_message: str,
        joint_age_sec: float | None = None,
        imu_age_sec: float | None = None,
        source_skew_sec: float | None = None,
    ) -> None:
        """Publish synchronization status at the configured diagnostic rate."""
        minimum_period_ns = int(
            1_000_000_000.0 / self._diagnostic_rate_hz
        )

        if now_ns - self._last_diagnostic_ns < minimum_period_ns:
            return

        self._last_diagnostic_ns = now_ns

        array = DiagnosticArray()
        array.header.stamp = self.get_clock().now().to_msg()

        status = DiagnosticStatus()
        status.level = level
        status.name = "humanoid_state_aggregator/synchronization"
        status.hardware_id = "asimov_v1"
        status.message = status_message

        status.values = [
            KeyValue(
                key="required_joint_count",
                value=str(len(CANONICAL_JOINTS)),
            ),
            KeyValue(
                key="joint_topic",
                value=self._joint_topic,
            ),
            KeyValue(
                key="imu_topic",
                value=self._imu_topic,
            ),
            KeyValue(
                key="ft_feedback_used",
                value="false",
            ),
            KeyValue(
                key="joint_validation",
                value=self._joint_error or "valid",
            ),
            KeyValue(
                key="imu_validation",
                value=self._imu_error or "valid",
            ),
        ]

        status.values.extend(
            [
                KeyValue(
                    key="suppressed_duplicate_count",
                    value=str(
                        self._suppressed_duplicate_count
                    ),
                ),
                KeyValue(
                    key="suppressed_out_of_order_count",
                    value=str(
                        self._suppressed_out_of_order_count
                    ),
                ),
                KeyValue(
                    key="time_epoch_reset_count",
                    value=str(
                        self._time_epoch_reset_count
                    ),
                ),
            ]
        )

        if joint_age_sec is not None:
            status.values.append(
                KeyValue(
                    key="joint_age_sec",
                    value=f"{joint_age_sec:.6f}",
                )
            )

        if imu_age_sec is not None:
            status.values.append(
                KeyValue(
                    key="imu_age_sec",
                    value=f"{imu_age_sec:.6f}",
                )
            )

        if source_skew_sec is not None:
            status.values.append(
                KeyValue(
                    key="source_skew_sec",
                    value=f"{source_skew_sec:.6f}",
                )
            )

        array.status = [status]
        self._diagnostic_publisher.publish(array)


def main(args: list[str] | None = None) -> None:
    """Run until ROS or the user requests shutdown."""
    rclpy.init(args=args)
    node = HumanoidStateAggregator()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        # ROS launch may already have shut down the context.
        pass
    finally:
        node.destroy_node()

        # Prevent a second rcl_shutdown call.
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
