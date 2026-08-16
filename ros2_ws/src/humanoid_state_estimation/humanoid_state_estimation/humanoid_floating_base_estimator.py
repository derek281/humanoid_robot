#!/usr/bin/env python3
"""Production Layer 03-03 floating-base estimator.

This estimator consumes the canonical synchronized HumanoidState stream and
the accepted Layer 03-04 ContactState stream.

The current contact estimator is driven from HumanoidState, not from
FloatingBaseState, so consuming ContactState here does not create the historical
floating-base -> contact -> floating-base circular dependency.

This implementation is intentionally conservative but support-aware:
- validates the canonical 25-joint synchronized state;
- validates pelvis orientation and angular velocity;
- evaluates left/right support-foot kinematics with the canonical Pinocchio model;
- maintains continuity-safe stationary support anchors in odom;
- reconstructs pelvis translation and support-constrained linear velocity;
- qualifies initial standing authority only for mutually consistent DOUBLE support;
- publishes support-derived translation/velocity with explicit uncertainty when
  qualified, and otherwise fails closed in MODE_DEGRADED without fabricating state.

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

def _quaternion_rotation_matrix(
    quaternion: QuaternionTuple,
) -> np.ndarray:
    """Return the 3x3 rotation matrix for an x,y,z,w quaternion."""

    x, y, z, w = _normalize_quaternion(
        quaternion
    )

    matrix = np.array(
        [
            [
                1.0 - 2.0 * (y * y + z * z),
                2.0 * (x * y - z * w),
                2.0 * (x * z + y * w),
            ],
            [
                2.0 * (x * y + z * w),
                1.0 - 2.0 * (x * x + z * z),
                2.0 * (y * z - x * w),
            ],
            [
                2.0 * (x * z - y * w),
                2.0 * (y * z + x * w),
                1.0 - 2.0 * (x * x + y * y),
            ],
        ],
        dtype=float,
    )

    if not np.all(np.isfinite(matrix)):
        raise ValueError(
            "quaternion rotation matrix contains non-finite values"
        )

    return matrix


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
        self.declare_parameter("maximum_double_support_position_disagreement_m", 0.010)
        self.declare_parameter("maximum_double_support_velocity_disagreement_mps", 0.050)
        self.declare_parameter("qualified_support_position_variance_m2", 1.0e-4)
        self.declare_parameter("qualified_support_linear_velocity_variance_m2ps2", 2.5e-3)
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
        self.maximum_double_support_position_disagreement_m = float(
            self.get_parameter(
                "maximum_double_support_position_disagreement_m"
            ).value
        )

        self.maximum_double_support_velocity_disagreement_mps = float(
            self.get_parameter(
                "maximum_double_support_velocity_disagreement_mps"
            ).value
        )
        self.qualified_support_position_variance_m2 = float(
            self.get_parameter(
                "qualified_support_position_variance_m2"
            ).value
        )
        self.qualified_support_linear_velocity_variance_m2ps2 = float(
            self.get_parameter(
                "qualified_support_linear_velocity_variance_m2ps2"
            ).value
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

        self._active_support_anchor = _safe_constant(
            FloatingBaseState,
            "ANCHOR_NONE",
            0,
        )

        self._left_anchor_odom: Optional[np.ndarray] = None
        self._right_anchor_odom: Optional[np.ndarray] = None

        # Timestamp of the most recent accepted support-based translational
        # correction.  This is source-time based so paused deterministic MuJoCo
        # validation does not acquire wall-clock age.
        self._last_translation_correction_stamp_ns: Optional[int] = None
        self._support_translation_active = False
        self._last_support_solution_reason = "SUPPORT_SOLUTION_UNAVAILABLE"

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
            "mode=contact_aware_support_qualified; "
            "translation_output=QUALIFIED_DOUBLE_SUPPORT_ONLY"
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

        self._left_foot_frame_id = int(
            self.model.getFrameId(
                "left_foot"
            )
        )

        self._right_foot_frame_id = int(
            self.model.getFrameId(
                "right_foot"
            )
        )

        left_parent_joint = int(
            self.model.frames[
                self._left_foot_frame_id
            ].parentJoint
        )

        right_parent_joint = int(
            self.model.frames[
                self._right_foot_frame_id
            ].parentJoint
        )

        if str(
            self.model.names[left_parent_joint]
        ) != "left_ankle_roll_joint":
            raise ValueError(
                "left_foot support frame is not attached "
                "to left_ankle_roll_joint"
            )

        if str(
            self.model.names[right_parent_joint]
        ) != "right_ankle_roll_joint":
            raise ValueError(
                "right_foot support frame is not attached "
                "to right_ankle_roll_joint"
            )

    def _build_pinocchio_state(
        self,
        message: HumanoidState,
    ):
        """Build pelvis-relative Pinocchio q/v from canonical HumanoidState."""

        # Keep the floating root at its neutral identity pose.
        # The two toe joints remain neutral because they are outside the
        # canonical 25-joint HumanoidState contract.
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

    def _compute_support_foot_kinematics(
        self,
        q,
        v,
    ):
        """Compute pelvis-relative support-frame position and velocity."""

        pin.forwardKinematics(
            self.model,
            self.data,
            q,
            v,
        )

        pin.updateFramePlacements(
            self.model,
            self.data,
        )

        left_position = np.array(
            self.data.oMf[
                self._left_foot_frame_id
            ].translation,
            dtype=float,
        ).copy()

        right_position = np.array(
            self.data.oMf[
                self._right_foot_frame_id
            ].translation,
            dtype=float,
        ).copy()

        left_motion = pin.getFrameVelocity(
            self.model,
            self.data,
            self._left_foot_frame_id,
            pin.ReferenceFrame.LOCAL_WORLD_ALIGNED,
        )

        right_motion = pin.getFrameVelocity(
            self.model,
            self.data,
            self._right_foot_frame_id,
            pin.ReferenceFrame.LOCAL_WORLD_ALIGNED,
        )

        left_linear_velocity = np.array(
            left_motion.linear,
            dtype=float,
        ).copy()

        right_linear_velocity = np.array(
            right_motion.linear,
            dtype=float,
        ).copy()

        for name, vector in (
            ("left_foot_position", left_position),
            ("right_foot_position", right_position),
            (
                "left_foot_linear_velocity",
                left_linear_velocity,
            ),
            (
                "right_foot_linear_velocity",
                right_linear_velocity,
            ),
        ):
            if vector.shape != (3,):
                raise ValueError(
                    f"{name} has unexpected shape "
                    f"{vector.shape}"
                )

            if not np.all(np.isfinite(vector)):
                raise ValueError(
                    f"{name} contains non-finite values"
                )

        return (
            left_position,
            right_position,
            left_linear_velocity,
            right_linear_velocity,
        )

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
        if (
            not math.isfinite(
                self.maximum_double_support_position_disagreement_m
            )
            or self.maximum_double_support_position_disagreement_m <= 0.0
        ):
            raise ValueError(
                "maximum_double_support_position_disagreement_m "
                "must be finite and > 0.0"
            )

        if (
            not math.isfinite(
                self.maximum_double_support_velocity_disagreement_mps
            )
            or self.maximum_double_support_velocity_disagreement_mps <= 0.0
        ):
            raise ValueError(
                "maximum_double_support_velocity_disagreement_mps "
                "must be finite and > 0.0"
            )

        if (
            not math.isfinite(
                self.qualified_support_position_variance_m2
            )
            or self.qualified_support_position_variance_m2 <= 0.0
        ):
            raise ValueError(
                "qualified_support_position_variance_m2 "
                "must be finite and > 0.0"
            )

        if (
            not math.isfinite(
                self.qualified_support_linear_velocity_variance_m2ps2
            )
            or self.qualified_support_linear_velocity_variance_m2ps2 <= 0.0
        ):
            raise ValueError(
                "qualified_support_linear_velocity_variance_m2ps2 "
                "must be finite and > 0.0"
            )

    def _reset_epoch(self) -> None:
        self._epoch = (self._epoch + 1) & 0xFFFFFFFF
        self._sequence = 0
        self._initial_yaw_rad = None
        self._latest_contact_state = None
        self._latest_contact_stamp_ns = None
        self._last_contact_reason = "CLEARED_ON_TIME_RESET"
        self._active_support_anchor = _safe_constant(
            FloatingBaseState,
            "ANCHOR_NONE",
            0,
        )
        
        self._left_anchor_odom = None
        self._right_anchor_odom = None
        self._last_translation_correction_stamp_ns = None
        self._support_translation_active = False
        self._last_support_solution_reason = "CLEARED_ON_TIME_RESET"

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
        """Reject any invalid or stale synchronized-state sample early."""

        # This estimator only accepts a fully synchronized, canonical joint+IMU
        # sample. Rejecting invalid packets here keeps the downstream kinematic
        # and support-constraint logic deterministic.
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

        # Contact aiding is optional and intentionally conservative: we only use
        # contact when it is newer than the state being built and still within the
        # configured freshness window.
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
    
    def _select_support_anchor(
        self,
        contact: Optional[ContactState],
    ) -> int:
        """Select a support anchor from semantic contact state."""

        # A support anchor is the active world-frame contact hypothesis used to
        # reconstruct odom translation. Only a semantically qualified contact
        # sample is allowed to switch the anchor.
        anchor_none = _safe_constant(
            FloatingBaseState,
            "ANCHOR_NONE",
            0,
        )

        anchor_left = _safe_constant(
            FloatingBaseState,
            "ANCHOR_LEFT",
            1,
        )

        anchor_right = _safe_constant(
            FloatingBaseState,
            "ANCHOR_RIGHT",
            2,
        )

        anchor_both = _safe_constant(
            FloatingBaseState,
            "ANCHOR_BOTH",
            3,
        )

        if contact is None:
            return anchor_none

        left_confidence = float(
            contact.left_contact_confidence
        )

        right_confidence = float(
            contact.right_contact_confidence
        )

        support_mode = int(
            contact.support_mode
        )

        left_qualified = (
            left_confidence
            >= self.minimum_support_confidence
        )

        right_qualified = (
            right_confidence
            >= self.minimum_support_confidence
        )

        if (
            support_mode
            == int(ContactState.SUPPORT_DOUBLE)
            and left_qualified
            and right_qualified
        ):
            return anchor_both

        if (
            support_mode
            == int(ContactState.SUPPORT_LEFT)
            and left_qualified
        ):
            return anchor_left

        if (
            support_mode
            == int(ContactState.SUPPORT_RIGHT)
            and right_qualified
        ):
            return anchor_right

        return anchor_none

    def _update_support_anchor_state(
        self,
        selected_anchor: int,
        pelvis_q: QuaternionTuple,
        left_foot_position_pelvis: np.ndarray,
        right_foot_position_pelvis: np.ndarray,
    ) -> None:
        """Initialize or transition stationary support anchors in odom."""

        # Keep the support anchors stable across transitions so the odom gauge is
        # not reset when the robot remains on the same foot or simply changes the
        # active support mode.
        anchor_none = _safe_constant(
            FloatingBaseState,
            "ANCHOR_NONE",
            0,
        )

        anchor_left = _safe_constant(
            FloatingBaseState,
            "ANCHOR_LEFT",
            1,
        )

        anchor_right = _safe_constant(
            FloatingBaseState,
            "ANCHOR_RIGHT",
            2,
        )

        anchor_both = _safe_constant(
            FloatingBaseState,
            "ANCHOR_BOTH",
            3,
        )

        valid_anchors = (
            anchor_none,
            anchor_left,
            anchor_right,
            anchor_both,
        )

        if int(selected_anchor) not in valid_anchors:
            raise ValueError(
                "selected support anchor is invalid: "
                f"{selected_anchor}"
            )

        if int(selected_anchor) == anchor_none:
            self._active_support_anchor = anchor_none
            self._left_anchor_odom = None
            self._right_anchor_odom = None
            return

        rotation_odom_from_pelvis = (
            _quaternion_rotation_matrix(
                pelvis_q
            )
        )

        left_offset_odom = (
            rotation_odom_from_pelvis
            @ left_foot_position_pelvis
        )

        right_offset_odom = (
            rotation_odom_from_pelvis
            @ right_foot_position_pelvis
        )

        for name, vector in (
            ("left_offset_odom", left_offset_odom),
            ("right_offset_odom", right_offset_odom),
        ):
            if vector.shape != (3,):
                raise ValueError(
                    f"{name} has unexpected shape "
                    f"{vector.shape}"
                )

            if not np.all(np.isfinite(vector)):
                raise ValueError(
                    f"{name} contains non-finite values"
                )

        previous_anchor = int(
            self._active_support_anchor
        )

        left_was_active = (
            previous_anchor == anchor_left
            or previous_anchor == anchor_both
        )

        right_was_active = (
            previous_anchor == anchor_right
            or previous_anchor == anchor_both
        )

        pelvis_position_odom = None

        # Prefer an already-active support foot so a support transition does
        # not reset the odom translation gauge.
        if (
            left_was_active
            and self._left_anchor_odom is not None
        ):
            pelvis_position_odom = (
                self._left_anchor_odom
                - left_offset_odom
            )

        elif (
            right_was_active
            and self._right_anchor_odom is not None
        ):
            pelvis_position_odom = (
                self._right_anchor_odom
                - right_offset_odom
            )

        if pelvis_position_odom is None:
            # No previous geometric anchor exists. Establish the odom gauge
            # with pelvis x=y=0. For single support, place that support frame
            # at z=0. For double support, center the two support-frame heights
            # around z=0 while preserving one common pelvis translation.
            if int(selected_anchor) == anchor_left:
                pelvis_z = -float(
                    left_offset_odom[2]
                )

            elif int(selected_anchor) == anchor_right:
                pelvis_z = -float(
                    right_offset_odom[2]
                )

            else:
                pelvis_z = -0.5 * (
                    float(left_offset_odom[2])
                    + float(right_offset_odom[2])
                )

            pelvis_position_odom = np.array(
                [
                    0.0,
                    0.0,
                    pelvis_z,
                ],
                dtype=float,
            )

        if not np.all(
            np.isfinite(
                pelvis_position_odom
            )
        ):
            raise ValueError(
                "support-anchor bootstrap pelvis position "
                "contains non-finite values"
            )

        if int(selected_anchor) == anchor_left:
            if (
                not left_was_active
                or self._left_anchor_odom is None
            ):
                self._left_anchor_odom = (
                    pelvis_position_odom
                    + left_offset_odom
                )

            self._right_anchor_odom = None

        elif int(selected_anchor) == anchor_right:
            if (
                not right_was_active
                or self._right_anchor_odom is None
            ):
                self._right_anchor_odom = (
                    pelvis_position_odom
                    + right_offset_odom
                )

            self._left_anchor_odom = None

        else:
            if (
                not left_was_active
                or self._left_anchor_odom is None
            ):
                self._left_anchor_odom = (
                    pelvis_position_odom
                    + left_offset_odom
                )

            if (
                not right_was_active
                or self._right_anchor_odom is None
            ):
                self._right_anchor_odom = (
                    pelvis_position_odom
                    + right_offset_odom
                )

        for name, anchor in (
            (
                "left_anchor_odom",
                self._left_anchor_odom,
            ),
            (
                "right_anchor_odom",
                self._right_anchor_odom,
            ),
        ):
            if anchor is not None:
                if anchor.shape != (3,):
                    raise ValueError(
                        f"{name} has unexpected shape "
                        f"{anchor.shape}"
                    )

                if not np.all(
                    np.isfinite(anchor)
                ):
                    raise ValueError(
                        f"{name} contains non-finite values"
                    )

        self._active_support_anchor = int(
            selected_anchor
        )

    def _compute_pelvis_position_from_support(
        self,
        pelvis_q: QuaternionTuple,
        left_foot_position_pelvis: np.ndarray,
        right_foot_position_pelvis: np.ndarray,
    ) -> Tuple[Optional[np.ndarray], float]:
        """Recover pelvis position in odom from the active stationary anchor."""

        # With a fixed support foot, the pelvis position is simply the support
        # anchor position minus the foot-to-pelvis offset expressed in the current
        # pelvis orientation. In double support we average both possible anchor
        # reconstructions and keep the position disagreement as a quality metric.
        anchor_none = _safe_constant(
            FloatingBaseState,
            "ANCHOR_NONE",
            0,
        )

        anchor_left = _safe_constant(
            FloatingBaseState,
            "ANCHOR_LEFT",
            1,
        )

        anchor_right = _safe_constant(
            FloatingBaseState,
            "ANCHOR_RIGHT",
            2,
        )

        anchor_both = _safe_constant(
            FloatingBaseState,
            "ANCHOR_BOTH",
            3,
        )

        active_anchor = int(
            self._active_support_anchor
        )

        if active_anchor == anchor_none:
            return None, 0.0

        rotation_odom_from_pelvis = (
            _quaternion_rotation_matrix(
                pelvis_q
            )
        )

        left_offset_odom = (
            rotation_odom_from_pelvis
            @ left_foot_position_pelvis
        )

        right_offset_odom = (
            rotation_odom_from_pelvis
            @ right_foot_position_pelvis
        )

        left_candidate = None
        right_candidate = None

        if active_anchor in (
            anchor_left,
            anchor_both,
        ):
            if self._left_anchor_odom is None:
                raise ValueError(
                    "left support is active but left odom anchor is missing"
                )

            left_candidate = (
                self._left_anchor_odom
                - left_offset_odom
            )

        if active_anchor in (
            anchor_right,
            anchor_both,
        ):
            if self._right_anchor_odom is None:
                raise ValueError(
                    "right support is active but right odom anchor is missing"
                )

            right_candidate = (
                self._right_anchor_odom
                - right_offset_odom
            )

        if active_anchor == anchor_left:
            pelvis_position_odom = left_candidate
            double_support_disagreement_m = 0.0

        elif active_anchor == anchor_right:
            pelvis_position_odom = right_candidate
            double_support_disagreement_m = 0.0

        elif active_anchor == anchor_both:
            if (
                left_candidate is None
                or right_candidate is None
            ):
                raise ValueError(
                    "double support requires both pelvis-position candidates"
                )

            double_support_disagreement_m = float(
                np.linalg.norm(
                    left_candidate
                    - right_candidate
                )
            )

            pelvis_position_odom = 0.5 * (
                left_candidate
                + right_candidate
            )

        else:
            raise ValueError(
                "unsupported active support anchor: "
                f"{active_anchor}"
            )

        if pelvis_position_odom is None:
            raise ValueError(
                "pelvis support position was not constructed"
            )

        pelvis_position_odom = np.array(
            pelvis_position_odom,
            dtype=float,
        ).copy()

        if pelvis_position_odom.shape != (3,):
            raise ValueError(
                "pelvis support position has unexpected shape "
                f"{pelvis_position_odom.shape}"
            )

        if not np.all(
            np.isfinite(
                pelvis_position_odom
            )
        ):
            raise ValueError(
                "pelvis support position contains non-finite values"
            )

        if not math.isfinite(
            double_support_disagreement_m
        ):
            raise ValueError(
                "double-support disagreement is non-finite"
            )

        return (
            pelvis_position_odom,
            double_support_disagreement_m,
        )
    
    def _compute_pelvis_linear_velocity_from_support(
        self,
        pelvis_q: QuaternionTuple,
        pelvis_angular_velocity_pelvis: Sequence[float],
        left_foot_position_pelvis: np.ndarray,
        right_foot_position_pelvis: np.ndarray,
        left_foot_velocity_pelvis: np.ndarray,
        right_foot_velocity_pelvis: np.ndarray,
    ) -> Tuple[Optional[np.ndarray], float]:
        """Recover pelvis linear velocity from a stationary support constraint."""

        # For a fixed support foot, pelvis linear motion is the rigid-body
        # velocity induced by the foot being stationary in odom. This makes the
        # support-state solution consistent with the measured pelvis angular rate.
        anchor_none = _safe_constant(
            FloatingBaseState,
            "ANCHOR_NONE",
            0,
        )

        anchor_left = _safe_constant(
            FloatingBaseState,
            "ANCHOR_LEFT",
            1,
        )

        anchor_right = _safe_constant(
            FloatingBaseState,
            "ANCHOR_RIGHT",
            2,
        )

        anchor_both = _safe_constant(
            FloatingBaseState,
            "ANCHOR_BOTH",
            3,
        )

        active_anchor = int(
            self._active_support_anchor
        )

        if active_anchor == anchor_none:
            return None, 0.0

        omega_pelvis = np.array(
            pelvis_angular_velocity_pelvis,
            dtype=float,
        ).copy()

        if omega_pelvis.shape != (3,):
            raise ValueError(
                "pelvis angular velocity has unexpected shape "
                f"{omega_pelvis.shape}"
            )

        if not np.all(
            np.isfinite(
                omega_pelvis
            )
        ):
            raise ValueError(
                "pelvis angular velocity contains non-finite values"
            )

        rotation_odom_from_pelvis = (
            _quaternion_rotation_matrix(
                pelvis_q
            )
        )

        left_candidate = None
        right_candidate = None

        if active_anchor in (
            anchor_left,
            anchor_both,
        ):
            if self._left_anchor_odom is None:
                raise ValueError(
                    "left support is active but left odom anchor is missing"
                )

            left_velocity_pelvis = -(
                np.cross(
                    omega_pelvis,
                    left_foot_position_pelvis,
                )
                + left_foot_velocity_pelvis
            )

            left_candidate = (
                rotation_odom_from_pelvis
                @ left_velocity_pelvis
            )

        if active_anchor in (
            anchor_right,
            anchor_both,
        ):
            if self._right_anchor_odom is None:
                raise ValueError(
                    "right support is active but right odom anchor is missing"
                )

            right_velocity_pelvis = -(
                np.cross(
                    omega_pelvis,
                    right_foot_position_pelvis,
                )
                + right_foot_velocity_pelvis
            )

            right_candidate = (
                rotation_odom_from_pelvis
                @ right_velocity_pelvis
            )

        if active_anchor == anchor_left:
            pelvis_velocity_odom = left_candidate
            double_support_velocity_disagreement_mps = 0.0

        elif active_anchor == anchor_right:
            pelvis_velocity_odom = right_candidate
            double_support_velocity_disagreement_mps = 0.0

        elif active_anchor == anchor_both:
            if (
                left_candidate is None
                or right_candidate is None
            ):
                raise ValueError(
                    "double support requires both "
                    "pelvis-velocity candidates"
                )

            double_support_velocity_disagreement_mps = float(
                np.linalg.norm(
                    left_candidate
                    - right_candidate
                )
            )

            pelvis_velocity_odom = 0.5 * (
                left_candidate
                + right_candidate
            )

        else:
            raise ValueError(
                "unsupported active support anchor: "
                f"{active_anchor}"
            )

        if pelvis_velocity_odom is None:
            raise ValueError(
                "pelvis support velocity was not constructed"
            )

        pelvis_velocity_odom = np.array(
            pelvis_velocity_odom,
            dtype=float,
        ).copy()

        if pelvis_velocity_odom.shape != (3,):
            raise ValueError(
                "pelvis support velocity has unexpected shape "
                f"{pelvis_velocity_odom.shape}"
            )

        if not np.all(
            np.isfinite(
                pelvis_velocity_odom
            )
        ):
            raise ValueError(
                "pelvis support velocity contains non-finite values"
            )

        if not math.isfinite(
            double_support_velocity_disagreement_mps
        ):
            raise ValueError(
                "double-support velocity disagreement "
                "is non-finite"
            )

        return (
            pelvis_velocity_odom,
            double_support_velocity_disagreement_mps,
        )
    
    def _qualify_support_solution(
        self,
        pelvis_position_odom: Optional[np.ndarray],
        pelvis_linear_velocity_odom: Optional[np.ndarray],
        double_support_position_disagreement_m: float,
        double_support_velocity_disagreement_mps: float,
    ) -> Tuple[bool, bool, str]:
        """Qualify the support solution for initial DOUBLE-support standing."""

        # A double-support estimate is only accepted when both feet agree on the
        # same pelvis translation and velocity within the configured thresholds.
        anchor_both = _safe_constant(
            FloatingBaseState,
            "ANCHOR_BOTH",
            3,
        )

        if int(self._active_support_anchor) != anchor_both:
            return (
                False,
                False,
                "DOUBLE_SUPPORT_REQUIRED",
            )

        if (
            pelvis_position_odom is None
            or pelvis_linear_velocity_odom is None
        ):
            return (
                False,
                False,
                "SUPPORT_SOLUTION_UNAVAILABLE",
            )

        pelvis_position_odom = np.asarray(
            pelvis_position_odom,
            dtype=float,
        )

        pelvis_linear_velocity_odom = np.asarray(
            pelvis_linear_velocity_odom,
            dtype=float,
        )

        if (
            pelvis_position_odom.shape != (3,)
            or pelvis_linear_velocity_odom.shape != (3,)
        ):
            return (
                False,
                False,
                "SUPPORT_SOLUTION_SHAPE_INVALID",
            )

        if (
            not np.all(
                np.isfinite(
                    pelvis_position_odom
                )
            )
            or not np.all(
                np.isfinite(
                    pelvis_linear_velocity_odom
                )
            )
        ):
            return (
                False,
                False,
                "SUPPORT_SOLUTION_NONFINITE",
            )

        if (
            not math.isfinite(
                double_support_position_disagreement_m
            )
            or not math.isfinite(
                double_support_velocity_disagreement_mps
            )
        ):
            return (
                False,
                True,
                "DOUBLE_SUPPORT_RESIDUAL_NONFINITE",
            )

        position_consistent = (
            double_support_position_disagreement_m
            <= self.maximum_double_support_position_disagreement_m
        )

        velocity_consistent = (
            double_support_velocity_disagreement_mps
            <= self.maximum_double_support_velocity_disagreement_mps
        )

        if not position_consistent:
            return (
                False,
                True,
                "DOUBLE_SUPPORT_POSITION_INCONSISTENT",
            )

        if not velocity_consistent:
            return (
                False,
                True,
                "DOUBLE_SUPPORT_VELOCITY_INCONSISTENT",
            )

        return (
            True,
            False,
            "DOUBLE_SUPPORT_SOLUTION_QUALIFIED",
        )
    
    def _decompose_qualified_support_state(
        self,
        pelvis_position_odom: np.ndarray,
        pelvis_linear_velocity_odom: np.ndarray,
        pelvis_q: QuaternionTuple,
        base_q: QuaternionTuple,
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Convert qualified DOUBLE-support state to message frame semantics."""

        # Once double support is qualified, split the solution into the base
        # footprint pose and the pelvis-local offset/velocity used by the output
        # message. This keeps the message payload consistent with the nominal
        # frame semantics used downstream.
        anchor_both = _safe_constant(
            FloatingBaseState,
            "ANCHOR_BOTH",
            3,
        )

        if int(self._active_support_anchor) != anchor_both:
            raise ValueError(
                "qualified support decomposition requires "
                "ANCHOR_BOTH"
            )

        if (
            self._left_anchor_odom is None
            or self._right_anchor_odom is None
        ):
            raise ValueError(
                "qualified double support requires both odom anchors"
            )

        pelvis_position_odom = np.asarray(
            pelvis_position_odom,
            dtype=float,
        ).copy()

        pelvis_linear_velocity_odom = np.asarray(
            pelvis_linear_velocity_odom,
            dtype=float,
        ).copy()

        left_anchor_odom = np.asarray(
            self._left_anchor_odom,
            dtype=float,
        )

        right_anchor_odom = np.asarray(
            self._right_anchor_odom,
            dtype=float,
        )

        for name, vector in (
            (
                "pelvis_position_odom",
                pelvis_position_odom,
            ),
            (
                "pelvis_linear_velocity_odom",
                pelvis_linear_velocity_odom,
            ),
            (
                "left_anchor_odom",
                left_anchor_odom,
            ),
            (
                "right_anchor_odom",
                right_anchor_odom,
            ),
        ):
            if vector.shape != (3,):
                raise ValueError(
                    f"{name} has unexpected shape "
                    f"{vector.shape}"
                )

            if not np.all(
                np.isfinite(
                    vector
                )
            ):
                raise ValueError(
                    f"{name} contains non-finite values"
                )

        rotation_odom_from_pelvis = (
            _quaternion_rotation_matrix(
                pelvis_q
            )
        )

        rotation_odom_from_base = (
            _quaternion_rotation_matrix(
                base_q
            )
        )

        support_plane_height_odom = 0.5 * (
            float(left_anchor_odom[2])
            + float(right_anchor_odom[2])
        )

        if not math.isfinite(
            support_plane_height_odom
        ):
            raise ValueError(
                "support-plane height is non-finite"
            )

        base_position_odom = np.array(
            [
                float(pelvis_position_odom[0]),
                float(pelvis_position_odom[1]),
                support_plane_height_odom,
            ],
            dtype=float,
        )

        pelvis_position_base = (
            rotation_odom_from_base.T
            @ (
                pelvis_position_odom
                - base_position_odom
            )
        )

        pelvis_linear_velocity_pelvis = (
            rotation_odom_from_pelvis.T
            @ pelvis_linear_velocity_odom
        )

        for name, vector in (
            (
                "base_position_odom",
                base_position_odom,
            ),
            (
                "pelvis_position_base",
                pelvis_position_base,
            ),
            (
                "pelvis_linear_velocity_pelvis",
                pelvis_linear_velocity_pelvis,
            ),
        ):
            if vector.shape != (3,):
                raise ValueError(
                    f"{name} has unexpected shape "
                    f"{vector.shape}"
                )

            if not np.all(
                np.isfinite(
                    vector
                )
            ):
                raise ValueError(
                    f"{name} contains non-finite values"
                )

        # Verify that the decomposition exactly reconstructs the
        # original pelvis translation.
        reconstructed_pelvis_position_odom = (
            base_position_odom
            + rotation_odom_from_base
            @ pelvis_position_base
        )

        reconstruction_error_m = float(
            np.linalg.norm(
                reconstructed_pelvis_position_odom
                - pelvis_position_odom
            )
        )

        if (
            not math.isfinite(
                reconstruction_error_m
            )
            or reconstruction_error_m > 1.0e-9
        ):
            raise ValueError(
                "support-state root translation decomposition "
                "failed reconstruction"
            )

        return (
            base_position_odom,
            pelvis_position_base,
            pelvis_linear_velocity_pelvis,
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

            (
                left_foot_position_pelvis,
                right_foot_position_pelvis,
                left_foot_velocity_pelvis,
                right_foot_velocity_pelvis,
            ) = self._compute_support_foot_kinematics(
                kinematic_q,
                kinematic_v,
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

            selected_support_anchor = (
                self._select_support_anchor(
                    contact
                )
            )

            self._update_support_anchor_state(
                selected_support_anchor,
                pelvis_q,
                left_foot_position_pelvis,
                right_foot_position_pelvis,
            )
            (
                pelvis_position_from_support_odom,
                double_support_disagreement_m,
            ) = self._compute_pelvis_position_from_support(
                pelvis_q,
                left_foot_position_pelvis,
                right_foot_position_pelvis,
            )
            (
                pelvis_linear_velocity_from_support_odom,
                double_support_velocity_disagreement_mps,
            ) = self._compute_pelvis_linear_velocity_from_support(
                pelvis_q,
                angular_values,
                left_foot_position_pelvis,
                right_foot_position_pelvis,
                left_foot_velocity_pelvis,
                right_foot_velocity_pelvis,
            )
            (
                support_solution_qualified,
                support_slip_suspected,
                support_solution_reason,
            ) = self._qualify_support_solution(
                pelvis_position_from_support_odom,
                pelvis_linear_velocity_from_support_odom,
                double_support_disagreement_m,
                double_support_velocity_disagreement_mps,
            )
            self._last_support_solution_reason = str(
                support_solution_reason
            )
            base_position_from_support_odom = None
            pelvis_position_from_support_base = None
            pelvis_linear_velocity_from_support_pelvis = None

            if support_solution_qualified:
                (
                    base_position_from_support_odom,
                    pelvis_position_from_support_base,
                    pelvis_linear_velocity_from_support_pelvis,
                ) = self._decompose_qualified_support_state(
                    pelvis_position_from_support_odom,
                    pelvis_linear_velocity_from_support_odom,
                    pelvis_q,
                    base_q,
                )

            output = FloatingBaseState()
            _copy_time(output.header.stamp, message.header.stamp)
            output.header.frame_id = self.odom_frame_id
            _safe_set(output, "sequence", int(self._sequence))
            _safe_set(output, "epoch", int(self._epoch))

            base_pose = output.base_footprint_pose_in_odom
            if support_solution_qualified:
                if base_position_from_support_odom is None:
                    raise ValueError(
                        "qualified support solution is missing "
                        "base-footprint position"
                    )

                base_pose.pose.position.x = float(
                    base_position_from_support_odom[0]
                )
                base_pose.pose.position.y = float(
                    base_position_from_support_odom[1]
                )
                base_pose.pose.position.z = float(
                    base_position_from_support_odom[2]
                )
            else:
                base_pose.pose.position.x = 0.0
                base_pose.pose.position.y = 0.0
                base_pose.pose.position.z = 0.0

            _copy_quaternion(base_pose.pose.orientation, base_q)

            if support_solution_qualified:
                base_pose.covariance = _diagonal_covariance(
                    (
                        self.qualified_support_position_variance_m2,
                        self.qualified_support_position_variance_m2,
                        self.qualified_support_position_variance_m2,
                        1.0e6,
                        1.0e6,
                        1.0e6,
                    )
                )
            else:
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

            if support_solution_qualified:
                if pelvis_position_from_support_base is None:
                    raise ValueError(
                        "qualified support solution is missing "
                        "pelvis-relative position"
                    )

                pelvis_pose.pose.position.x = float(
                    pelvis_position_from_support_base[0]
                )
                pelvis_pose.pose.position.y = float(
                    pelvis_position_from_support_base[1]
                )
                pelvis_pose.pose.position.z = float(
                    pelvis_position_from_support_base[2]
                )
            else:
                pelvis_pose.pose.position.x = 0.0
                pelvis_pose.pose.position.y = 0.0
                pelvis_pose.pose.position.z = (
                    self.nominal_pelvis_height_m
                )
            _copy_quaternion(
                pelvis_pose.pose.orientation,
                pelvis_relative_q,
            )
            if support_solution_qualified:
                pelvis_pose.covariance = _diagonal_covariance(
                    (
                        self.qualified_support_position_variance_m2,
                        self.qualified_support_position_variance_m2,
                        self.qualified_support_position_variance_m2,
                        0.02,
                        0.02,
                        1.0e6,
                    )
                )
            else:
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

            if support_solution_qualified:
                if pelvis_linear_velocity_from_support_pelvis is None:
                    raise ValueError(
                        "qualified support solution is missing "
                        "pelvis-frame linear velocity"
                    )

                twist.twist.linear.x = float(
                    pelvis_linear_velocity_from_support_pelvis[0]
                )
                twist.twist.linear.y = float(
                    pelvis_linear_velocity_from_support_pelvis[1]
                )
                twist.twist.linear.z = float(
                    pelvis_linear_velocity_from_support_pelvis[2]
                )
            else:
                twist.twist.linear.x = 0.0
                twist.twist.linear.y = 0.0
                twist.twist.linear.z = 0.0

            twist.twist.angular.x = angular_values[0]
            twist.twist.angular.y = angular_values[1]
            twist.twist.angular.z = angular_values[2]
            if support_solution_qualified:
                twist.covariance = _diagonal_covariance(
                    (
                        self.qualified_support_linear_velocity_variance_m2ps2,
                        self.qualified_support_linear_velocity_variance_m2ps2,
                        self.qualified_support_linear_velocity_variance_m2ps2,
                        0.02,
                        0.02,
                        0.02,
                    )
                )
            else:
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

            if support_solution_qualified:
                self._last_translation_correction_stamp_ns = stamp_ns
                self._support_translation_active = True
                translation_correction_age_sec = 0.0
            else:
                self._support_translation_active = False
                if self._last_translation_correction_stamp_ns is None:
                    # No accepted correction has occurred in this epoch. Keep
                    # the field finite; validity/status remain fail-closed.
                    translation_correction_age_sec = 0.0
                else:
                    translation_correction_age_sec = max(
                        0.0,
                        (
                            stamp_ns
                            - self._last_translation_correction_stamp_ns
                        ) / 1.0e9,
                    )

            _safe_set(
                output,
                "translation_correction_age_sec",
                float(translation_correction_age_sec),
            )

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

            # The support authority fields describe only accepted estimator
            # constraints. Raw contact metadata above is intentionally separate.
            anchor_none = _safe_constant(
                FloatingBaseState,
                "ANCHOR_NONE",
                0,
            )

            if support_solution_qualified:
                output_support_mode = _safe_constant(
                    FloatingBaseState,
                    "SUPPORT_DOUBLE",
                    4,
                )
                output_active_anchor = int(
                    self._active_support_anchor
                )
            elif support_slip_suspected:
                output_support_mode = _safe_constant(
                    FloatingBaseState,
                    "SUPPORT_INCONSISTENT",
                    6,
                )
                output_active_anchor = anchor_none
            else:
                output_support_mode = _safe_constant(
                    FloatingBaseState,
                    "SUPPORT_NONE",
                    1,
                )
                output_active_anchor = anchor_none

            _safe_set(output, "support_mode", output_support_mode)
            _safe_set(
                output,
                "active_support_anchor",
                output_active_anchor,
            )
            _safe_set(
                output,
                "support_constraint_active",
                bool(support_solution_qualified),
            )
            _safe_set(
                output,
                "slip_suspected",
                bool(support_slip_suspected),
            )
            _safe_set(output, "external_aiding_active", False)

            _safe_set(output, "orientation_valid", True)

            # Yaw is initialized relative to the first IMU sample but has no
            # independent heading observation in this implementation.
            _safe_set(output, "heading_valid", False)

            _safe_set(output, "angular_velocity_valid", True)
            _safe_set(
                output,
                "linear_velocity_valid",
                bool(support_solution_qualified),
            )
            _safe_set(
                output,
                "position_valid",
                bool(support_solution_qualified),
            )
            _safe_set(
                output,
                "height_valid",
                bool(support_solution_qualified),
            )
            _safe_set(
                output,
                "support_valid",
                bool(support_solution_qualified),
            )
            _safe_set(output, "timing_valid", True)
            _safe_set(
                output,
                "complete_state_valid",
                bool(support_solution_qualified),
            )

            if support_solution_qualified:
                estimator_mode = _safe_constant(
                    FloatingBaseState,
                    "MODE_READY",
                    2,
                )
                status_code = _safe_constant(
                    FloatingBaseState,
                    "STATUS_OK",
                    0,
                )
                status_reason = (
                    "state ready; qualified double-support translation "
                    "aiding active"
                )
            elif support_slip_suspected:
                estimator_mode = _safe_constant(
                    FloatingBaseState,
                    "MODE_DEGRADED",
                    3,
                )
                status_code = _safe_constant(
                    FloatingBaseState,
                    "STATUS_CONTACT_REJECTED",
                    7,
                )
                status_reason = (
                    "support constraint rejected: "
                    f"{support_solution_reason}"
                )
            else:
                estimator_mode = _safe_constant(
                    FloatingBaseState,
                    "MODE_DEGRADED",
                    3,
                )
                status_code = _safe_constant(
                    FloatingBaseState,
                    "STATUS_NO_TRANSLATION_AIDING",
                    6,
                )
                status_reason = (
                    "orientation valid; no accepted support translation "
                    f"aiding: {support_solution_reason}"
                )

            _safe_set(output, "estimator_mode", estimator_mode)
            _safe_set(output, "status_code", status_code)
            _safe_set(output, "status_reason", status_reason)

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
        if support_solution_qualified:
            self._last_reason = "READY_DOUBLE_SUPPORT"
        elif support_slip_suspected:
            self._last_reason = "DEGRADED_CONTACT_REJECTED"
        else:
            self._last_reason = "DEGRADED_NO_TRANSLATION_AIDING"

    def _publish_diagnostics(self) -> None:
        if self._last_reason.startswith("READY"):
            level = DiagnosticStatus.OK
        elif (
            self._last_reason.startswith("DEGRADED")
            or self._last_reason == "WAITING_FOR_INPUT"
        ):
            level = DiagnosticStatus.WARN
        else:
            level = DiagnosticStatus.ERROR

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
                    "support_solution": self._last_support_solution_reason,
                    "active_support_anchor": self._active_support_anchor,
                    "translation_aiding": (
                        "support_anchor"
                        if self._support_translation_active
                        else "inactive"
                    ),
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
