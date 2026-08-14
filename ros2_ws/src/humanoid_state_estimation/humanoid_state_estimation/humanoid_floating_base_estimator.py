#!/usr/bin/env python3
"""Production Layer 03-03 floating-base estimator.

This estimator consumes the canonical synchronized HumanoidState stream and
the accepted Layer 03-04 ContactState stream.

The current contact estimator is driven from HumanoidState, not from
FloatingBaseState, so consuming ContactState here does not create the historical
floating-base -> contact -> floating-base circular dependency.

This implementation is intentionally conservative:
- validates the canonical 25-joint synchronized state;
- validates pelvis orientation and angular velocity;
- publishes the orientation component of FloatingBaseState;
- accepts and propagates fresh, valid contact metadata;
- does NOT fabricate support-foot anchoring, pelvis translation, pelvis linear
  velocity, or support-constrained height;
- therefore remains MODE_DEGRADED and complete_state_valid=False until the
  translational/contact-kinematics stage is implemented.

The node has no actuator authority.
"""

from __future__ import annotations

import math

import numpy as np
import pinocchio as pin
from pathlib import Path
from typing import Optional, Sequence, Tuple

from ament_index_python.packages import get_package_share_directory
import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from humanoid_control_msgs.msg import ContactState, FloatingBaseState, HumanoidState
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)

QuaternionTuple = Tuple[float, float, float, float]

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


def _reliable_qos(depth: int = 10) -> QoSProfile:
    return QoSProfile(
        history=HistoryPolicy.KEEP_LAST,
        depth=depth,
        reliability=ReliabilityPolicy.RELIABLE,
        durability=DurabilityPolicy.VOLATILE,
    )


def _finite(values: Sequence[float]) -> bool:
    return all(math.isfinite(float(value)) for value in values)


def _time_to_ns(stamp) -> int:
    return int(stamp.sec) * 1_000_000_000 + int(stamp.nanosec)


def _copy_time(destination, source) -> None:
    destination.sec = int(source.sec)
    destination.nanosec = int(source.nanosec)


def _safe_set(message, field_name: str, value) -> None:
    if hasattr(message, field_name):
        setattr(message, field_name, value)


def _safe_constant(message_type, name: str, fallback: int) -> int:
    return int(getattr(message_type, name, fallback))


def _copy_quaternion(destination, quaternion: QuaternionTuple) -> None:
    destination.x = float(quaternion[0])
    destination.y = float(quaternion[1])
    destination.z = float(quaternion[2])
    destination.w = float(quaternion[3])


def _diagonal_covariance(diagonal: Sequence[float]) -> list[float]:
    if len(diagonal) != 6:
        raise ValueError("covariance diagonal must contain exactly six values")

    covariance = [0.0] * 36
    for index, value in enumerate(diagonal):
        covariance[index * 6 + index] = float(value)
    return covariance


def _quaternion_from_message(message) -> QuaternionTuple:
    return (
        float(message.x),
        float(message.y),
        float(message.z),
        float(message.w),
    )


def _normalize_quaternion(quaternion: QuaternionTuple) -> QuaternionTuple:
    if not _finite(quaternion):
        raise ValueError("quaternion contains non-finite values")

    norm = math.sqrt(sum(component * component for component in quaternion))
    if norm <= 1.0e-9:
        raise ValueError("quaternion norm is too small")

    return tuple(component / norm for component in quaternion)  # type: ignore[return-value]


def _quaternion_inverse(quaternion: QuaternionTuple) -> QuaternionTuple:
    x, y, z, w = _normalize_quaternion(quaternion)
    return (-x, -y, -z, w)


def _quaternion_multiply(
    left: QuaternionTuple,
    right: QuaternionTuple,
) -> QuaternionTuple:
    lx, ly, lz, lw = left
    rx, ry, rz, rw = right

    return (
        lw * rx + lx * rw + ly * rz - lz * ry,
        lw * ry - lx * rz + ly * rw + lz * rx,
        lw * rz + lx * ry - ly * rx + lz * rw,
        lw * rw - lx * rx - ly * ry - lz * rz,
    )


def _quaternion_to_rpy(
    quaternion: QuaternionTuple,
) -> Tuple[float, float, float]:
    x, y, z, w = _normalize_quaternion(quaternion)

    sinr_cosp = 2.0 * (w * x + y * z)
    cosr_cosp = 1.0 - 2.0 * (x * x + y * y)
    roll = math.atan2(sinr_cosp, cosr_cosp)

    sinp = 2.0 * (w * y - z * x)
    if abs(sinp) >= 1.0:
        pitch = math.copysign(math.pi / 2.0, sinp)
    else:
        pitch = math.asin(sinp)

    siny_cosp = 2.0 * (w * z + x * y)
    cosy_cosp = 1.0 - 2.0 * (y * y + z * z)
    yaw = math.atan2(siny_cosp, cosy_cosp)

    return roll, pitch, yaw


def _yaw_quaternion(yaw: float) -> QuaternionTuple:
    half = 0.5 * float(yaw)
    return (0.0, 0.0, math.sin(half), math.cos(half))


def _diagnostic_array(
    stamp,
    name: str,
    level: bytes,
    message: str,
    values: dict[str, object],
) -> DiagnosticArray:
    array = DiagnosticArray()
    array.header.stamp = stamp

    status = DiagnosticStatus()
    status.name = name
    status.hardware_id = "asimov_v1"
    status.level = level
    status.message = str(message)
    status.values = [
        KeyValue(key=str(key), value=str(value))
        for key, value in values.items()
    ]

    array.status = [status]
    return array


class HumanoidFloatingBaseEstimator(Node):
    """Publish a conservative contact-aware floating-base state."""

    def __init__(self) -> None:
        super().__init__("humanoid_floating_base_estimator")

        self.declare_parameter(
            "synchronized_state_topic",
            "/humanoid/state/synchronized",
        )
        self.declare_parameter(
            "contact_state_topic",
            "/humanoid/state/contact",
        )
        self.declare_parameter(
            "floating_base_state_topic",
            "/humanoid/state/floating_base",
        )
        self.declare_parameter("diagnostics_topic", "/diagnostics")

        self.declare_parameter("odom_frame_id", "odom")
        self.declare_parameter(
            "base_footprint_frame_id",
            "base_footprint",
        )
        self.declare_parameter("pelvis_frame_id", "pelvis_link")

        # Optional explicit model override.
        # An empty value resolves the canonical MJCF from the installed
        # humanoid_mujoco package share directory.
        self.declare_parameter("model_file", "")

        self.declare_parameter("expected_joint_count", 25)

        # Retained for compatibility/diagnostics only. It is not declared valid
        # as a support-constrained pelvis height in this implementation.
        self.declare_parameter("nominal_pelvis_height_m", 0.596347328087)

        self.declare_parameter("max_joint_state_age_sec", 0.100)
        self.declare_parameter("max_imu_age_sec", 0.100)
        self.declare_parameter("max_joint_imu_skew_sec", 0.050)
        self.declare_parameter("max_contact_state_age_sec", 0.150)

        self.declare_parameter("minimum_support_confidence", 0.50)
        self.declare_parameter("enable_contact_aiding", True)

        self.synchronized_state_topic = str(
            self.get_parameter("synchronized_state_topic").value
        )
        self.contact_state_topic = str(
            self.get_parameter("contact_state_topic").value
        )
        self.floating_base_state_topic = str(
            self.get_parameter("floating_base_state_topic").value
        )
        self.diagnostics_topic = str(
            self.get_parameter("diagnostics_topic").value
        )

        self.odom_frame_id = str(
            self.get_parameter("odom_frame_id").value
        )
        self.base_footprint_frame_id = str(
            self.get_parameter("base_footprint_frame_id").value
        )
        self.pelvis_frame_id = str(
            self.get_parameter("pelvis_frame_id").value
        )

        requested_model_file = str(
            self.get_parameter("model_file").value
        ).strip()

        if requested_model_file:
            model_path = Path(
                requested_model_file
            ).expanduser()
        else:
            model_path = (
                Path(
                    get_package_share_directory(
                        "humanoid_mujoco"
                    )
                )
                / "models"
                / "asimo"
                / "xmls"
                / "asimov_integration.xml"
            )

        self.model_file = str(
            model_path.resolve()
        )

        self.expected_joint_count = int(
            self.get_parameter("expected_joint_count").value
        )
        self.nominal_pelvis_height_m = float(
            self.get_parameter("nominal_pelvis_height_m").value
        )
        self.max_joint_state_age_sec = float(
            self.get_parameter("max_joint_state_age_sec").value
        )
        self.max_imu_age_sec = float(
            self.get_parameter("max_imu_age_sec").value
        )
        self.max_joint_imu_skew_sec = float(
            self.get_parameter("max_joint_imu_skew_sec").value
        )
        self.max_contact_state_age_sec = float(
            self.get_parameter("max_contact_state_age_sec").value
        )
        self.minimum_support_confidence = float(
            self.get_parameter("minimum_support_confidence").value
        )
        self.enable_contact_aiding = bool(
            self.get_parameter("enable_contact_aiding").value
        )

        

        self._validate_configuration()

        self.model = pin.buildModelFromMJCF(
            self.model_file
        )
        self.data = self.model.createData()

        self._validate_kinematic_model()

        self._sequence = 0
        self._epoch = 0
        self._last_stamp_ns: Optional[int] = None
        self._initial_yaw_rad: Optional[float] = None

        self._latest_contact_state: Optional[ContactState] = None
        self._latest_contact_stamp_ns: Optional[int] = None

        self._published = 0
        self._rejected = 0
        self._contact_received = 0
        self._contact_rejected = 0
        self._last_reason = "WAITING_FOR_INPUT"
        self._last_contact_reason = "WAITING_FOR_CONTACT"

        qos = _reliable_qos(10)

        self._publisher = self.create_publisher(
            FloatingBaseState,
            self.floating_base_state_topic,
            qos,
        )
        self._diagnostics_publisher = self.create_publisher(
            DiagnosticArray,
            self.diagnostics_topic,
            qos,
        )

        self._state_subscription = self.create_subscription(
            HumanoidState,
            self.synchronized_state_topic,
            self._on_state,
            qos,
        )
        self._contact_subscription = self.create_subscription(
            ContactState,
            self.contact_state_topic,
            self._on_contact,
            qos,
        )

        self.create_timer(1.0, self._publish_diagnostics)

        self.get_logger().info(
             "HUMANOID_FLOATING_BASE_ESTIMATOR STARTED: "
            f"state_input={self.synchronized_state_topic}; "
            f"contact_input={self.contact_state_topic}; "
            f"output={self.floating_base_state_topic}; "
            f"model_file={self.model_file}; "
            f"pinocchio_nq={self.model.nq}; "
            f"pinocchio_nv={self.model.nv}; "
            "mode=contact_aware_orientation_degraded; "
            "translation_output=INVALID"
        )

    def _validate_kinematic_model(self) -> None:
        if self.model.nq != 34:
            raise ValueError(
                f"unexpected Pinocchio nq: {self.model.nq}"
            )

        if self.model.nv != 33:
            raise ValueError(
                f"unexpected Pinocchio nv: {self.model.nv}"
            )

        if self.model.njoints != 29:
            raise ValueError(
                "unexpected Pinocchio joint count: "
                f"{self.model.njoints}"
            )

        root_joint = self.model.joints[1]

        if (
            root_joint.nq != 7
            or root_joint.nv != 6
            or str(self.model.names[1]) != "floating_base"
        ):
            raise ValueError(
                "canonical floating-base root contract is invalid"
            )

        joint_kinematic_map: dict[str, Tuple[int, int]] = {}

        for joint_name in CANONICAL_JOINTS:
            joint_id = self.model.getJointId(
                joint_name
            )

            if joint_id == 0:
                raise ValueError(
                    "canonical joint missing from Pinocchio model: "
                    f"{joint_name}"
                )

            joint = self.model.joints[joint_id]

            if joint.nq != 1 or joint.nv != 1:
                raise ValueError(
                    "canonical joint has unexpected dimension: "
                    f"{joint_name} "
                    f"nq={joint.nq} nv={joint.nv}"
                )

            joint_kinematic_map[joint_name] = (
                int(joint.idx_q),
                int(joint.idx_v),
            )

        self._joint_kinematic_map = joint_kinematic_map

        for frame_name in (
            self.pelvis_frame_id,
            "left_foot",
            "right_foot",
        ):
            if not self.model.existFrame(frame_name):
                raise ValueError(
                    "required Pinocchio frame missing: "
                    f"{frame_name}"
                )
            
    def _build_pinocchio_state(
        self,
        message: HumanoidState,
    ):
        """Build pelvis-relative Pinocchio q/v from canonical HumanoidState."""

        # Keep the Pinocchio free-flyer at its neutral identity pose.
        #
        # left_toe_joint and right_toe_joint also remain neutral because
        # they are not members of the canonical 25-joint HumanoidState
        # contract.
        q = pin.neutral(self.model)

        v = np.zeros(
            self.model.nv,
            dtype=float,
        )

        name_to_source_index = {
            str(name): index
            for index, name in enumerate(
                message.joint_names
            )
        }

        for joint_name in CANONICAL_JOINTS:
            if joint_name not in name_to_source_index:
                raise ValueError(
                    "canonical joint missing while building "
                    f"Pinocchio state: {joint_name}"
                )

            source_index = name_to_source_index[
                joint_name
            ]

            idx_q, idx_v = self._joint_kinematic_map[
                joint_name
            ]

            q[idx_q] = float(
                message.position[source_index]
            )

            v[idx_v] = float(
                message.velocity[source_index]
            )

        if not np.all(np.isfinite(q)):
            raise ValueError(
                "constructed Pinocchio q contains non-finite values"
            )

        if not np.all(np.isfinite(v)):
            raise ValueError(
                "constructed Pinocchio v contains non-finite values"
            )

        return q, v

    def _validate_configuration(self) -> None:
        for parameter_name, value in (
            ("synchronized_state_topic", self.synchronized_state_topic),
            ("contact_state_topic", self.contact_state_topic),
            ("floating_base_state_topic", self.floating_base_state_topic),
            ("diagnostics_topic", self.diagnostics_topic),
            ("odom_frame_id", self.odom_frame_id),
            ("base_footprint_frame_id", self.base_footprint_frame_id),
            ("pelvis_frame_id", self.pelvis_frame_id),
            ("model_file", self.model_file),
        ):
            if not value.strip():
                raise ValueError(f"{parameter_name} must not be empty")

        if self.expected_joint_count <= 0:
            raise ValueError(
                "expected_joint_count must be positive"
            )

        model_path = Path(
            self.model_file
        )

        if not model_path.is_file():
            raise ValueError(
                "model_file does not exist or is not a file: "
                f"{self.model_file}"
            )

        if self.expected_joint_count != len(CANONICAL_JOINTS):
            raise ValueError(
                "expected_joint_count must match the canonical "
                f"ASIMOV joint count ({len(CANONICAL_JOINTS)})"
            )
            

        for parameter_name, value in (
            ("nominal_pelvis_height_m", self.nominal_pelvis_height_m),
            ("max_joint_state_age_sec", self.max_joint_state_age_sec),
            ("max_imu_age_sec", self.max_imu_age_sec),
            ("max_joint_imu_skew_sec", self.max_joint_imu_skew_sec),
            ("max_contact_state_age_sec", self.max_contact_state_age_sec),
            ("minimum_support_confidence", self.minimum_support_confidence),
        ):
            if not math.isfinite(value):
                raise ValueError(f"{parameter_name} must be finite")

        if self.max_joint_state_age_sec <= 0.0:
            raise ValueError("max_joint_state_age_sec must be positive")
        if self.max_imu_age_sec <= 0.0:
            raise ValueError("max_imu_age_sec must be positive")
        if self.max_joint_imu_skew_sec <= 0.0:
            raise ValueError("max_joint_imu_skew_sec must be positive")
        if self.max_contact_state_age_sec <= 0.0:
            raise ValueError("max_contact_state_age_sec must be positive")
        if not 0.0 <= self.minimum_support_confidence <= 1.0:
            raise ValueError(
                "minimum_support_confidence must be within [0.0, 1.0]"
            )

    def _reset_epoch(self) -> None:
        self._epoch = (self._epoch + 1) & 0xFFFFFFFF
        self._sequence = 0
        self._initial_yaw_rad = None
        self._latest_contact_state = None
        self._latest_contact_stamp_ns = None
        self._last_contact_reason = "CLEARED_ON_TIME_RESET"

    def _on_contact(self, message: ContactState) -> None:
        """Accept the newest control-qualified contact observation."""

        self._contact_received += 1

        try:
            stamp_ns = _time_to_ns(message.header.stamp)
            if stamp_ns <= 0:
                raise ValueError("contact header timestamp is zero")

            if not bool(message.synchronized_inputs):
                raise ValueError("contact synchronized_inputs is false")

            if not bool(message.estimate_valid):
                raise ValueError("contact estimate_valid is false")

            confidences = (
                float(message.left_contact_confidence),
                float(message.right_contact_confidence),
            )
            if not _finite(confidences):
                raise ValueError("contact confidence is non-finite")

            if any(value < 0.0 or value > 1.0 for value in confidences):
                raise ValueError("contact confidence is outside [0.0, 1.0]")

            self._latest_contact_state = message
            self._latest_contact_stamp_ns = stamp_ns
            self._last_contact_reason = "CONTACT_VALID"

        except (ValueError, AttributeError) as error:
            self._contact_rejected += 1
            self._latest_contact_state = None
            self._latest_contact_stamp_ns = None
            self._last_contact_reason = f"CONTACT_REJECTED: {error}"

    def _validate_state(self, message: HumanoidState) -> int:
        if not bool(message.synchronized):
            raise ValueError("synchronized is false")

        if not bool(message.joint_state_valid):
            raise ValueError("joint_state_valid is false")

        if not bool(message.imu_valid):
            raise ValueError("imu_valid is false")

        if len(message.joint_names) != self.expected_joint_count:
            raise ValueError(
                f"joint count {len(message.joint_names)} does not equal "
                f"{self.expected_joint_count}"
            )
        
        joint_names = [
            str(name)
            for name in message.joint_names
        ]

        if any(
            not name
            or name != name.strip()
            for name in joint_names
        ):
            raise ValueError(
                "joint_names contains an empty or whitespace-padded name"
            )

        if len(set(joint_names)) != self.expected_joint_count:
            raise ValueError(
                "joint_names contains duplicate entries"
            )

        received_joint_set = set(joint_names)
        canonical_joint_set = set(CANONICAL_JOINTS)

        missing_joints = [
            name
            for name in CANONICAL_JOINTS
            if name not in received_joint_set
        ]

        unexpected_joints = [
            name
            for name in joint_names
            if name not in canonical_joint_set
        ]

        if missing_joints or unexpected_joints:
            raise ValueError(
                "joint_names does not match canonical ASIMOV contract: "
                f"missing={missing_joints}; "
                f"unexpected={unexpected_joints}"
            )

        if len(message.position) != self.expected_joint_count:
            raise ValueError("position array length is invalid")

        if len(message.velocity) != self.expected_joint_count:
            raise ValueError("velocity array length is invalid")

        if not _finite(message.position):
            raise ValueError("joint position contains non-finite values")

        if not _finite(message.velocity):
            raise ValueError("joint velocity contains non-finite values")

        joint_age_sec = float(message.joint_age_sec)
        imu_age_sec = float(message.imu_age_sec)
        source_skew_sec = float(message.source_skew_sec)

        if (
            not math.isfinite(joint_age_sec)
            or joint_age_sec < 0.0
            or joint_age_sec > self.max_joint_state_age_sec
        ):
            raise ValueError(
                f"joint-state age is invalid: {joint_age_sec:.6f}s"
            )

        if (
            not math.isfinite(imu_age_sec)
            or imu_age_sec < 0.0
            or imu_age_sec > self.max_imu_age_sec
        ):
            raise ValueError(
                f"IMU age is invalid: {imu_age_sec:.6f}s"
            )

        if (
            not math.isfinite(source_skew_sec)
            or source_skew_sec < 0.0
            or source_skew_sec > self.max_joint_imu_skew_sec
        ):
            raise ValueError(
                f"joint/IMU skew is invalid: {source_skew_sec:.6f}s"
            )

        stamp_ns = _time_to_ns(message.header.stamp)
        if stamp_ns <= 0:
            raise ValueError("header timestamp is zero")

        if (
            self._last_stamp_ns is not None
            and stamp_ns < self._last_stamp_ns
        ):
            self._reset_epoch()

        if (
            self._last_stamp_ns is not None
            and stamp_ns == self._last_stamp_ns
        ):
            raise ValueError("duplicate state timestamp")

        return stamp_ns

    def _fresh_contact(
        self,
        state_stamp_ns: int,
    ) -> Tuple[Optional[ContactState], float]:
        """Return the latest contact state only when fresh for this state."""

        if not self.enable_contact_aiding:
            return None, 0.0

        if (
            self._latest_contact_state is None
            or self._latest_contact_stamp_ns is None
        ):
            return None, 0.0

        age_sec = (
            state_stamp_ns - self._latest_contact_stamp_ns
        ) / 1.0e9

        # A small negative age can occur because the two callbacks are
        # asynchronous. Reject a contact sample materially newer than the
        # state being constructed.
        if age_sec < -0.010:
            return None, 0.0

        age_sec = max(0.0, age_sec)

        if age_sec > self.max_contact_state_age_sec:
            return None, age_sec

        return self._latest_contact_state, age_sec

    @staticmethod
    def _map_support_mode(contact: ContactState) -> int:
        support_mode = int(contact.support_mode)

        if support_mode == int(ContactState.SUPPORT_LEFT):
            return _safe_constant(
                FloatingBaseState,
                "SUPPORT_LEFT",
                2,
            )

        if support_mode == int(ContactState.SUPPORT_RIGHT):
            return _safe_constant(
                FloatingBaseState,
                "SUPPORT_RIGHT",
                3,
            )

        if support_mode == int(ContactState.SUPPORT_DOUBLE):
            return _safe_constant(
                FloatingBaseState,
                "SUPPORT_DOUBLE",
                4,
            )

        if support_mode == int(ContactState.SUPPORT_FLIGHT):
            return _safe_constant(
                FloatingBaseState,
                "SUPPORT_NONE",
                1,
            )

        return _safe_constant(
            FloatingBaseState,
            "SUPPORT_UNKNOWN",
            0,
        )

    def _on_state(self, message: HumanoidState) -> None:
        """Build one conservative root estimate."""

        try:
            stamp_ns = self._validate_state(message)

            kinematic_q, kinematic_v = (
                self._build_pinocchio_state(
                    message
                )
            )

            pelvis_q_sensor = _normalize_quaternion(
                _quaternion_from_message(message.pelvis_orientation)
            )
            _, _, yaw_sensor = _quaternion_to_rpy(
                pelvis_q_sensor
            )

            if self._initial_yaw_rad is None:
                self._initial_yaw_rad = yaw_sensor

            reference_inverse = _quaternion_inverse(
                _yaw_quaternion(self._initial_yaw_rad)
            )
            pelvis_q = _normalize_quaternion(
                _quaternion_multiply(
                    reference_inverse,
                    pelvis_q_sensor,
                )
            )

            _, _, yaw = _quaternion_to_rpy(pelvis_q)
            base_q = _yaw_quaternion(yaw)
            pelvis_relative_q = _normalize_quaternion(
                _quaternion_multiply(
                    _quaternion_inverse(base_q),
                    pelvis_q,
                )
            )

            angular = message.pelvis_angular_velocity
            angular_values = (
                float(angular.x),
                float(angular.y),
                float(angular.z),
            )
            if not _finite(angular_values):
                raise ValueError(
                    "pelvis angular velocity contains non-finite values"
                )

            contact, contact_age_sec = self._fresh_contact(stamp_ns)

            output = FloatingBaseState()
            _copy_time(output.header.stamp, message.header.stamp)
            output.header.frame_id = self.odom_frame_id
            _safe_set(output, "sequence", int(self._sequence))
            _safe_set(output, "epoch", int(self._epoch))

            base_pose = output.base_footprint_pose_in_odom
            base_pose.pose.position.x = 0.0
            base_pose.pose.position.y = 0.0
            base_pose.pose.position.z = 0.0
            _copy_quaternion(base_pose.pose.orientation, base_q)
            base_pose.covariance = _diagonal_covariance(
                (
                    1.0e6,
                    1.0e6,
                    1.0e6,
                    1.0e6,
                    1.0e6,
                    1.0e6,
                )
            )

            pelvis_pose = output.pelvis_pose_in_base_footprint
            pelvis_pose.pose.position.x = 0.0
            pelvis_pose.pose.position.y = 0.0
            pelvis_pose.pose.position.z = self.nominal_pelvis_height_m
            _copy_quaternion(
                pelvis_pose.pose.orientation,
                pelvis_relative_q,
            )
            pelvis_pose.covariance = _diagonal_covariance(
                (
                    1.0e6,
                    1.0e6,
                    1.0e6,
                    0.02,
                    0.02,
                    1.0e6,
                )
            )

            twist = output.pelvis_twist_in_pelvis
            twist.twist.linear.x = 0.0
            twist.twist.linear.y = 0.0
            twist.twist.linear.z = 0.0
            twist.twist.angular.x = angular_values[0]
            twist.twist.angular.y = angular_values[1]
            twist.twist.angular.z = angular_values[2]
            twist.covariance = _diagonal_covariance(
                (
                    1.0e6,
                    1.0e6,
                    1.0e6,
                    0.02,
                    0.02,
                    0.02,
                )
            )

            _copy_time(
                output.joint_state_stamp,
                message.joint_stamp,
            )
            _copy_time(
                output.imu_stamp,
                message.imu_stamp,
            )

            _safe_set(output, "external_odom_present", False)
            _safe_set(
                output,
                "joint_state_age_sec",
                float(message.joint_age_sec),
            )
            _safe_set(
                output,
                "imu_age_sec",
                float(message.imu_age_sec),
            )
            _safe_set(
                output,
                "joint_imu_skew_sec",
                float(message.source_skew_sec),
            )
            _safe_set(output, "external_odom_age_sec", 0.0)
            _safe_set(output, "propagation_age_sec", 0.0)
            _safe_set(output, "translation_correction_age_sec", 0.0)

            if contact is not None:
                _safe_set(output, "contact_state_present", True)
                _copy_time(
                    output.contact_state_stamp,
                    contact.header.stamp,
                )
                _safe_set(
                    output,
                    "contact_state_age_sec",
                    float(contact_age_sec),
                )
                _safe_set(
                    output,
                    "support_mode",
                    self._map_support_mode(contact),
                )
                _safe_set(
                    output,
                    "left_contact_confidence",
                    float(contact.left_contact_confidence),
                )
                _safe_set(
                    output,
                    "right_contact_confidence",
                    float(contact.right_contact_confidence),
                )
            else:
                _safe_set(output, "contact_state_present", False)
                _safe_set(output, "contact_state_age_sec", 0.0)
                _safe_set(
                    output,
                    "support_mode",
                    _safe_constant(
                        FloatingBaseState,
                        "SUPPORT_UNKNOWN",
                        0,
                    ),
                )
                _safe_set(output, "left_contact_confidence", 0.0)
                _safe_set(output, "right_contact_confidence", 0.0)

            # Contact metadata is now represented, but no contact observation
            # is yet converted into a stationary world-frame foot anchor.
            _safe_set(
                output,
                "active_support_anchor",
                _safe_constant(
                    FloatingBaseState,
                    "ANCHOR_NONE",
                    0,
                ),
            )
            _safe_set(output, "support_constraint_active", False)
            _safe_set(output, "slip_suspected", False)
            _safe_set(output, "external_aiding_active", False)

            _safe_set(output, "orientation_valid", True)

            # Yaw is initialized relative to the first IMU sample but has no
            # independent heading observation in this implementation.
            _safe_set(output, "heading_valid", False)

            _safe_set(output, "angular_velocity_valid", True)

            # Do not claim these components until support-foot kinematics or
            # another approved translational observation is implemented.
            _safe_set(output, "linear_velocity_valid", False)
            _safe_set(output, "position_valid", False)
            _safe_set(output, "height_valid", False)
            _safe_set(output, "support_valid", False)
            _safe_set(output, "timing_valid", True)
            _safe_set(output, "complete_state_valid", False)

            _safe_set(
                output,
                "estimator_mode",
                _safe_constant(
                    FloatingBaseState,
                    "MODE_DEGRADED",
                    3,
                ),
            )
            _safe_set(
                output,
                "status_code",
                _safe_constant(
                    FloatingBaseState,
                    "STATUS_NO_TRANSLATION_AIDING",
                    6,
                ),
            )

            if contact is not None:
                status_reason = (
                    "orientation valid; fresh contact state represented; "
                    "support-anchor translation and linear velocity not yet "
                    "implemented"
                )
            else:
                status_reason = (
                    "orientation valid; waiting for fresh valid contact state "
                    "and support-anchor translation implementation"
                )

            _safe_set(
                output,
                "status_reason",
                status_reason,
            )

        except (ValueError, AttributeError) as error:
            self._rejected += 1
            self._last_reason = f"REJECTED: {error}"
            return

        self._publisher.publish(output)
        self._published += 1
        self._sequence = (
            self._sequence + 1
        ) & 0xFFFFFFFFFFFFFFFF
        self._last_stamp_ns = stamp_ns
        self._last_reason = (
            "DEGRADED_CONTACT_AWARE"
            if contact is not None
            else "DEGRADED_WAITING_FOR_CONTACT"
        )

    def _publish_diagnostics(self) -> None:
        level = (
            DiagnosticStatus.WARN
            if self._last_reason.startswith("DEGRADED")
            or self._last_reason == "WAITING_FOR_INPUT"
            else DiagnosticStatus.ERROR
        )

        contact_present = self._latest_contact_state is not None

        self._diagnostics_publisher.publish(
            _diagnostic_array(
                stamp=self.get_clock().now().to_msg(),
                name="layer03/floating_base_estimator",
                level=level,
                message=self._last_reason,
                values={
                    "published": self._published,
                    "rejected": self._rejected,
                    "epoch": self._epoch,
                    "contact_received": self._contact_received,
                    "contact_rejected": self._contact_rejected,
                    "contact_cached": contact_present,
                    "contact_status": self._last_contact_reason,
                    "translation_aiding": "not_implemented",
                    "command_authority": "none",
                },
            )
        )


def main(args=None) -> None:
    rclpy.init(args=args)
    node = HumanoidFloatingBaseEstimator()

    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        try:
            node.destroy_node()
        except Exception:
            pass

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
