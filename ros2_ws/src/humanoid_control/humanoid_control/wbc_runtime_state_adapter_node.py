#!/usr/bin/env python3
"""
Layer 05-05.04 — ASIMOV v1 WBC runtime state adapter.

This node adapts the three canonical Layer-03 state interfaces into a
conservative whole-body-control state contract:

    /humanoid/state/synchronized   HumanoidState
    /humanoid/state/floating_base  FloatingBaseState
    /humanoid/state/contact        ContactState
                         |
                         v
                  q in R^32, v in R^31
                         |
                         v
                    diagnostics only

The node is intentionally READ ONLY. It never publishes actuator commands,
activates controllers, authorizes Layer-04 safety, or writes to the safe effort
controller.

Validity ownership:
* HumanoidState: joint_state_valid, imu_valid, synchronized, joint arrays.
* FloatingBaseState: complete_state_valid, estimator_mode, status_code,
  root-state validity flags and base/pelvis state.
* ContactState: estimate_valid, synchronized_inputs, support/contact flags.

The adapter fails closed on missing, stale, skewed, non-finite, or explicitly
invalid state. In particular, the current Layer-03 estimator may legitimately
publish complete_state_valid=false; the adapter must remain alive while
reporting wbc_input_ready=false.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)

from humanoid_control_msgs.msg import ContactState, FloatingBaseState, HumanoidState


NQ = 32
NV = 31
JOINT_COUNT = 25

CANONICAL_JOINT_ORDER: Tuple[str, ...] = (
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


def _stamp_ns(stamp) -> int:
    return int(stamp.sec) * 1_000_000_000 + int(stamp.nanosec)


def _header_stamp_ns(message) -> int:
    return _stamp_ns(message.header.stamp)


def _finite(values: Sequence[float]) -> bool:
    return all(math.isfinite(float(value)) for value in values)


def _normalize_quaternion(
    x: float,
    y: float,
    z: float,
    w: float,
) -> Tuple[float, float, float, float]:
    values = (float(x), float(y), float(z), float(w))

    if not _finite(values):
        raise ValueError("quaternion contains non-finite values")

    norm = math.sqrt(sum(value * value for value in values))

    if norm <= 1.0e-12:
        raise ValueError("quaternion norm is zero")

    return tuple(value / norm for value in values)  # type: ignore[return-value]


def _quat_multiply(
    left: Tuple[float, float, float, float],
    right: Tuple[float, float, float, float],
) -> Tuple[float, float, float, float]:
    lx, ly, lz, lw = left
    rx, ry, rz, rw = right

    return (
        lw * rx + lx * rw + ly * rz - lz * ry,
        lw * ry - lx * rz + ly * rw + lz * rx,
        lw * rz + lx * ry - ly * rx + lz * rw,
        lw * rw - lx * rx - ly * ry - lz * rz,
    )


def _rotate_vector(
    quaternion: Tuple[float, float, float, float],
    vector: Tuple[float, float, float],
) -> Tuple[float, float, float]:
    x, y, z, w = quaternion
    vx, vy, vz = vector

    r00 = 1.0 - 2.0 * (y * y + z * z)
    r01 = 2.0 * (x * y - z * w)
    r02 = 2.0 * (x * z + y * w)

    r10 = 2.0 * (x * y + z * w)
    r11 = 1.0 - 2.0 * (x * x + z * z)
    r12 = 2.0 * (y * z - x * w)

    r20 = 2.0 * (x * z - y * w)
    r21 = 2.0 * (y * z + x * w)
    r22 = 1.0 - 2.0 * (x * x + y * y)

    return (
        r00 * vx + r01 * vy + r02 * vz,
        r10 * vx + r11 * vy + r12 * vz,
        r20 * vx + r21 * vy + r22 * vz,
    )


def _diagnostic_array(
    stamp,
    level,
    message: str,
    values: Dict[str, object],
) -> DiagnosticArray:
    array = DiagnosticArray()
    array.header.stamp = stamp

    status = DiagnosticStatus()
    # ROS 2 Humble on this project exposes DiagnosticStatus constants as the
    # one-byte representation expected by the generated Python setter.
    status.level = level
    status.name = "humanoid_control/wbc_runtime_state_adapter"
    status.hardware_id = "asimov_v1"
    status.message = str(message)
    status.values = [
        KeyValue(key=str(key), value=str(value))
        for key, value in values.items()
    ]

    array.status = [status]
    return array


class WbcRuntimeStateAdapterNode(Node):
    """Read-only Layer-03 to WBC generalized-state adapter."""

    def __init__(self) -> None:
        super().__init__("wbc_runtime_state_adapter")

        self.declare_parameter(
            "synchronized_state_topic",
            "/humanoid/state/synchronized",
        )
        self.declare_parameter(
            "floating_base_state_topic",
            "/humanoid/state/floating_base",
        )
        self.declare_parameter(
            "contact_state_topic",
            "/humanoid/state/contact",
        )
        self.declare_parameter(
            "model_diagnostics_topic",
            "/humanoid/control/wbc/model_diagnostics",
        )
        self.declare_parameter("diagnostics_topic", "/diagnostics")

        self.declare_parameter("evaluation_rate_hz", 100.0)
        self.declare_parameter("diagnostic_rate_hz", 10.0)

        self.declare_parameter("humanoid_state_stale_timeout_sec", 0.150)
        self.declare_parameter("floating_base_stale_timeout_sec", 0.150)
        self.declare_parameter("contact_state_stale_timeout_sec", 0.150)

        self.declare_parameter("maximum_state_skew_sec", 0.050)
        self.declare_parameter("maximum_contact_skew_sec", 0.050)
        self.declare_parameter("future_tolerance_sec", 0.050)

        self.declare_parameter("expected_joint_count", JOINT_COUNT)
        self.declare_parameter("expected_nq", NQ)
        self.declare_parameter("expected_nv", NV)

        self.declare_parameter("command_output_enabled", False)
        self.declare_parameter("publish_standard_diagnostics", True)

        self.synchronized_state_topic = str(
            self.get_parameter("synchronized_state_topic").value
        )
        self.floating_base_state_topic = str(
            self.get_parameter("floating_base_state_topic").value
        )
        self.contact_state_topic = str(
            self.get_parameter("contact_state_topic").value
        )
        self.model_diagnostics_topic = str(
            self.get_parameter("model_diagnostics_topic").value
        )
        self.diagnostics_topic = str(
            self.get_parameter("diagnostics_topic").value
        )

        self.evaluation_rate_hz = float(
            self.get_parameter("evaluation_rate_hz").value
        )
        self.diagnostic_rate_hz = float(
            self.get_parameter("diagnostic_rate_hz").value
        )

        self.humanoid_state_stale_timeout_sec = float(
            self.get_parameter("humanoid_state_stale_timeout_sec").value
        )
        self.floating_base_stale_timeout_sec = float(
            self.get_parameter("floating_base_stale_timeout_sec").value
        )
        self.contact_state_stale_timeout_sec = float(
            self.get_parameter("contact_state_stale_timeout_sec").value
        )

        self.maximum_state_skew_sec = float(
            self.get_parameter("maximum_state_skew_sec").value
        )
        self.maximum_contact_skew_sec = float(
            self.get_parameter("maximum_contact_skew_sec").value
        )
        self.future_tolerance_sec = float(
            self.get_parameter("future_tolerance_sec").value
        )

        self.expected_joint_count = int(
            self.get_parameter("expected_joint_count").value
        )
        self.expected_nq = int(self.get_parameter("expected_nq").value)
        self.expected_nv = int(self.get_parameter("expected_nv").value)

        self.command_output_enabled = bool(
            self.get_parameter("command_output_enabled").value
        )
        self.publish_standard_diagnostics = bool(
            self.get_parameter("publish_standard_diagnostics").value
        )

        self._validate_configuration()

        self.latest_humanoid: Optional[HumanoidState] = None
        self.latest_floating: Optional[FloatingBaseState] = None
        self.latest_contact: Optional[ContactState] = None

        self.humanoid_receive_ns: Optional[int] = None
        self.floating_receive_ns: Optional[int] = None
        self.contact_receive_ns: Optional[int] = None

        self.last_q: Optional[List[float]] = None
        self.last_v: Optional[List[float]] = None

        self.last_model_state_valid = False
        self.last_contact_valid = False
        self.last_wbc_input_ready = False
        self.last_reason = "no HumanoidState received"
        self.last_state_skew_sec = math.inf
        self.last_contact_skew_sec = math.inf

        self._last_logged_state: Optional[
            Tuple[bool, bool, bool, str]
        ] = None

        qos = _reliable_qos(10)

        self.humanoid_subscription = self.create_subscription(
            HumanoidState,
            self.synchronized_state_topic,
            self._humanoid_callback,
            qos,
        )
        self.floating_subscription = self.create_subscription(
            FloatingBaseState,
            self.floating_base_state_topic,
            self._floating_callback,
            qos,
        )
        self.contact_subscription = self.create_subscription(
            ContactState,
            self.contact_state_topic,
            self._contact_callback,
            qos,
        )

        self.model_diagnostics_publisher = self.create_publisher(
            DiagnosticArray,
            self.model_diagnostics_topic,
            qos,
        )

        self.standard_diagnostics_publisher = None
        if self.publish_standard_diagnostics:
            self.standard_diagnostics_publisher = self.create_publisher(
                DiagnosticArray,
                self.diagnostics_topic,
                qos,
            )

        self.evaluation_timer = self.create_timer(
            1.0 / self.evaluation_rate_hz,
            self._evaluate,
        )
        self.diagnostic_timer = self.create_timer(
            1.0 / self.diagnostic_rate_hz,
            self._publish_diagnostics,
        )

        self.get_logger().info(
            "WBC runtime state adapter started: "
            f"q={self.expected_nq}, "
            f"v={self.expected_nv}, "
            "command_output=DISABLED"
        )

    def _validate_configuration(self) -> None:
        topics = {
            "synchronized_state_topic": self.synchronized_state_topic,
            "floating_base_state_topic": self.floating_base_state_topic,
            "contact_state_topic": self.contact_state_topic,
            "model_diagnostics_topic": self.model_diagnostics_topic,
            "diagnostics_topic": self.diagnostics_topic,
        }

        for name, topic in topics.items():
            if not topic or not topic.startswith("/"):
                raise ValueError(
                    f"{name} must be a non-empty absolute topic: {topic!r}"
                )

        for name, value in (
            ("evaluation_rate_hz", self.evaluation_rate_hz),
            ("diagnostic_rate_hz", self.diagnostic_rate_hz),
            (
                "humanoid_state_stale_timeout_sec",
                self.humanoid_state_stale_timeout_sec,
            ),
            (
                "floating_base_stale_timeout_sec",
                self.floating_base_stale_timeout_sec,
            ),
            (
                "contact_state_stale_timeout_sec",
                self.contact_state_stale_timeout_sec,
            ),
            ("maximum_state_skew_sec", self.maximum_state_skew_sec),
            ("maximum_contact_skew_sec", self.maximum_contact_skew_sec),
        ):
            if not math.isfinite(value) or value <= 0.0:
                raise ValueError(f"{name} must be positive and finite")

        if (
            not math.isfinite(self.future_tolerance_sec)
            or self.future_tolerance_sec < 0.0
        ):
            raise ValueError(
                "future_tolerance_sec must be non-negative and finite"
            )

        if self.expected_joint_count != JOINT_COUNT:
            raise ValueError(
                f"expected_joint_count must remain {JOINT_COUNT}"
            )

        if self.expected_nq != NQ:
            raise ValueError(f"expected_nq must remain {NQ}")

        if self.expected_nv != NV:
            raise ValueError(f"expected_nv must remain {NV}")

        if self.command_output_enabled:
            raise ValueError(
                "Layer 05-05.04 forbids command_output_enabled=true"
            )

    def _humanoid_callback(self, message: HumanoidState) -> None:
        self.latest_humanoid = message
        self.humanoid_receive_ns = int(self.get_clock().now().nanoseconds)

    def _floating_callback(self, message: FloatingBaseState) -> None:
        self.latest_floating = message
        self.floating_receive_ns = int(self.get_clock().now().nanoseconds)

    def _contact_callback(self, message: ContactState) -> None:
        self.latest_contact = message
        self.contact_receive_ns = int(self.get_clock().now().nanoseconds)

    def _source_age_sec(self, now_ns: int, stamp_ns: int) -> float:
        if stamp_ns <= 0:
            return math.inf

        age = (now_ns - stamp_ns) * 1.0e-9

        if age < -self.future_tolerance_sec:
            return math.inf

        return max(0.0, age)

    def _receipt_age_sec(
        self,
        now_ns: int,
        receive_ns: Optional[int],
    ) -> float:
        if receive_ns is None:
            return math.inf

        age = (now_ns - receive_ns) * 1.0e-9

        if age < -self.future_tolerance_sec:
            return math.inf

        return max(0.0, age)

    def _validate_humanoid(
        self,
        now_ns: int,
    ) -> Tuple[bool, str, Dict[str, object]]:
        message = self.latest_humanoid

        if message is None:
            return False, "no HumanoidState received", {}

        source_stamp_ns = _header_stamp_ns(message)
        source_age = self._source_age_sec(now_ns, source_stamp_ns)
        receipt_age = self._receipt_age_sec(
            now_ns,
            self.humanoid_receive_ns,
        )

        if source_age > self.humanoid_state_stale_timeout_sec:
            return (
                False,
                f"HumanoidState source stale ({source_age:.6f} s)",
                {},
            )

        if receipt_age > self.humanoid_state_stale_timeout_sec:
            return (
                False,
                f"HumanoidState receipt stale ({receipt_age:.6f} s)",
                {},
            )

        if not bool(message.joint_state_valid):
            return False, "HumanoidState joint_state_valid=false", {}

        if not bool(message.imu_valid):
            return False, "HumanoidState imu_valid=false", {}

        if not bool(message.synchronized):
            return False, "HumanoidState synchronized=false", {}

        names = [str(name) for name in message.joint_names]

        if len(names) != self.expected_joint_count:
            return (
                False,
                "HumanoidState joint count mismatch "
                f"({len(names)} != {self.expected_joint_count})",
                {},
            )

        if len(set(names)) != len(names):
            return False, "HumanoidState duplicate joint names", {}

        if tuple(names) != CANONICAL_JOINT_ORDER:
            return False, "HumanoidState canonical joint order mismatch", {}

        positions = [float(value) for value in message.position]
        velocities = [float(value) for value in message.velocity]

        if len(positions) != self.expected_joint_count:
            return False, "HumanoidState position length mismatch", {}

        if len(velocities) != self.expected_joint_count:
            return False, "HumanoidState velocity length mismatch", {}

        if not _finite(positions):
            return (
                False,
                "HumanoidState position contains non-finite value",
                {},
            )

        if not _finite(velocities):
            return (
                False,
                "HumanoidState velocity contains non-finite value",
                {},
            )

        return (
            True,
            "OK",
            {
                "message": message,
                "stamp_ns": source_stamp_ns,
                "source_age_sec": source_age,
                "receipt_age_sec": receipt_age,
                "positions": positions,
                "velocities": velocities,
            },
        )

    def _validate_floating(
        self,
        now_ns: int,
    ) -> Tuple[bool, str, Dict[str, object]]:
        message = self.latest_floating

        if message is None:
            return False, "no FloatingBaseState received", {}

        source_stamp_ns = _header_stamp_ns(message)
        source_age = self._source_age_sec(now_ns, source_stamp_ns)
        receipt_age = self._receipt_age_sec(
            now_ns,
            self.floating_receive_ns,
        )

        base_metadata = {
            "message": message,
            "stamp_ns": source_stamp_ns,
            "source_age_sec": source_age,
            "receipt_age_sec": receipt_age,
        }

        if source_age > self.floating_base_stale_timeout_sec:
            return (
                False,
                f"FloatingBaseState source stale ({source_age:.6f} s)",
                base_metadata,
            )

        if receipt_age > self.floating_base_stale_timeout_sec:
            return (
                False,
                f"FloatingBaseState receipt stale ({receipt_age:.6f} s)",
                base_metadata,
            )

        if not bool(message.complete_state_valid):
            return (
                False,
                "FloatingBaseState complete_state_valid=false",
                base_metadata,
            )

        if int(message.estimator_mode) != int(FloatingBaseState.MODE_READY):
            return (
                False,
                "FloatingBaseState estimator_mode is not MODE_READY",
                base_metadata,
            )

        if int(message.status_code) != int(FloatingBaseState.STATUS_OK):
            return (
                False,
                "FloatingBaseState status_code is not STATUS_OK",
                base_metadata,
            )

        required_flags = (
            ("orientation_valid", bool(message.orientation_valid)),
            ("angular_velocity_valid", bool(message.angular_velocity_valid)),
            ("linear_velocity_valid", bool(message.linear_velocity_valid)),
            ("position_valid", bool(message.position_valid)),
            ("height_valid", bool(message.height_valid)),
            ("support_valid", bool(message.support_valid)),
            ("timing_valid", bool(message.timing_valid)),
        )

        for name, valid in required_flags:
            if not valid:
                return (
                    False,
                    f"FloatingBaseState {name}=false",
                    base_metadata,
                )

        try:
            base_pose = message.base_footprint_pose_in_odom.pose
            pelvis_pose = message.pelvis_pose_in_base_footprint.pose
            pelvis_twist = message.pelvis_twist_in_pelvis.twist

            base_q = _normalize_quaternion(
                base_pose.orientation.x,
                base_pose.orientation.y,
                base_pose.orientation.z,
                base_pose.orientation.w,
            )
            pelvis_q_relative = _normalize_quaternion(
                pelvis_pose.orientation.x,
                pelvis_pose.orientation.y,
                pelvis_pose.orientation.z,
                pelvis_pose.orientation.w,
            )

            relative_position = (
                float(pelvis_pose.position.x),
                float(pelvis_pose.position.y),
                float(pelvis_pose.position.z),
            )

            if not _finite(relative_position):
                return (
                    False,
                    "FloatingBaseState pelvis position non-finite",
                    base_metadata,
                )

            rotated_relative = _rotate_vector(base_q, relative_position)

            pelvis_position_odom = (
                float(base_pose.position.x) + rotated_relative[0],
                float(base_pose.position.y) + rotated_relative[1],
                float(base_pose.position.z) + rotated_relative[2],
            )

            pelvis_orientation_odom = _normalize_quaternion(
                *_quat_multiply(base_q, pelvis_q_relative)
            )

            linear_velocity = (
                float(pelvis_twist.linear.x),
                float(pelvis_twist.linear.y),
                float(pelvis_twist.linear.z),
            )
            angular_velocity = (
                float(pelvis_twist.angular.x),
                float(pelvis_twist.angular.y),
                float(pelvis_twist.angular.z),
            )

            if not _finite(pelvis_position_odom):
                return (
                    False,
                    "FloatingBaseState reconstructed position non-finite",
                    base_metadata,
                )

            if not _finite(linear_velocity):
                return (
                    False,
                    "FloatingBaseState linear velocity non-finite",
                    base_metadata,
                )

            if not _finite(angular_velocity):
                return (
                    False,
                    "FloatingBaseState angular velocity non-finite",
                    base_metadata,
                )

        except (AttributeError, TypeError, ValueError) as error:
            return (
                False,
                f"FloatingBaseState geometry invalid: {error}",
                base_metadata,
            )

        return (
            True,
            "OK",
            {
                **base_metadata,
                "pelvis_position_odom": pelvis_position_odom,
                "pelvis_orientation_odom": pelvis_orientation_odom,
                "linear_velocity": linear_velocity,
                "angular_velocity": angular_velocity,
            },
        )

    def _validate_contact(
        self,
        now_ns: int,
    ) -> Tuple[bool, str, Dict[str, object]]:
        message = self.latest_contact

        if message is None:
            return False, "no ContactState received", {}

        source_stamp_ns = _header_stamp_ns(message)
        source_age = self._source_age_sec(now_ns, source_stamp_ns)
        receipt_age = self._receipt_age_sec(
            now_ns,
            self.contact_receive_ns,
        )

        base_metadata = {
            "message": message,
            "stamp_ns": source_stamp_ns,
            "source_age_sec": source_age,
            "receipt_age_sec": receipt_age,
        }

        if source_age > self.contact_state_stale_timeout_sec:
            return (
                False,
                f"ContactState source stale ({source_age:.6f} s)",
                base_metadata,
            )

        if receipt_age > self.contact_state_stale_timeout_sec:
            return (
                False,
                f"ContactState receipt stale ({receipt_age:.6f} s)",
                base_metadata,
            )

        if not bool(message.estimate_valid):
            return False, "ContactState estimate_valid=false", base_metadata

        if not bool(message.synchronized_inputs):
            return (
                False,
                "ContactState synchronized_inputs=false",
                base_metadata,
            )

        mode = int(message.support_mode)
        left = bool(message.left_contact)
        right = bool(message.right_contact)

        expected_flags = {
            int(ContactState.SUPPORT_LEFT): (True, False),
            int(ContactState.SUPPORT_RIGHT): (False, True),
            int(ContactState.SUPPORT_DOUBLE): (True, True),
            int(ContactState.SUPPORT_FLIGHT): (False, False),
        }

        if mode not in expected_flags:
            return (
                False,
                f"ContactState support_mode invalid ({mode})",
                base_metadata,
            )

        if (left, right) != expected_flags[mode]:
            return (
                False,
                "ContactState support/contact flags inconsistent",
                base_metadata,
            )

        confidences = (
            float(message.left_contact_confidence),
            float(message.right_contact_confidence),
        )

        if not _finite(confidences):
            return False, "ContactState confidence non-finite", base_metadata

        if any(value < 0.0 or value > 1.0 for value in confidences):
            return (
                False,
                "ContactState confidence outside [0,1]",
                base_metadata,
            )

        return (
            True,
            "OK",
            {
                **base_metadata,
                "support_mode": mode,
                "left_contact": left,
                "right_contact": right,
                "left_contact_confidence": confidences[0],
                "right_contact_confidence": confidences[1],
            },
        )

    def _assemble_generalized_state(
        self,
        humanoid: Dict[str, object],
        floating: Dict[str, object],
    ) -> Tuple[List[float], List[float]]:
        positions = list(humanoid["positions"])  # type: ignore[arg-type]
        velocities = list(humanoid["velocities"])  # type: ignore[arg-type]

        px, py, pz = floating["pelvis_position_odom"]  # type: ignore[misc]
        qx, qy, qz, qw = floating["pelvis_orientation_odom"]  # type: ignore[misc]

        vx, vy, vz = floating["linear_velocity"]  # type: ignore[misc]
        wx, wy, wz = floating["angular_velocity"]  # type: ignore[misc]

        q = [
            float(px),
            float(py),
            float(pz),
            float(qx),
            float(qy),
            float(qz),
            float(qw),
            *[float(value) for value in positions],
        ]

        v = [
            float(vx),
            float(vy),
            float(vz),
            float(wx),
            float(wy),
            float(wz),
            *[float(value) for value in velocities],
        ]

        if len(q) != self.expected_nq:
            raise RuntimeError(
                f"assembled q length {len(q)} != {self.expected_nq}"
            )

        if len(v) != self.expected_nv:
            raise RuntimeError(
                f"assembled v length {len(v)} != {self.expected_nv}"
            )

        if not _finite(q):
            raise RuntimeError("assembled q contains non-finite values")

        if not _finite(v):
            raise RuntimeError("assembled v contains non-finite values")

        return q, v

    def _evaluate(self) -> None:
        now = self.get_clock().now()
        now_ns = int(now.nanoseconds)

        humanoid_ok, humanoid_reason, humanoid = self._validate_humanoid(
            now_ns
        )
        floating_ok, floating_reason, floating = self._validate_floating(
            now_ns
        )
        contact_ok, contact_reason, contact = self._validate_contact(
            now_ns
        )

        model_state_valid = humanoid_ok and floating_ok

        state_skew_sec = math.inf
        contact_skew_sec = math.inf

        if humanoid and floating:
            humanoid_stamp = int(humanoid.get("stamp_ns", 0))
            floating_stamp = int(floating.get("stamp_ns", 0))

            if humanoid_stamp > 0 and floating_stamp > 0:
                state_skew_sec = (
                    abs(humanoid_stamp - floating_stamp) * 1.0e-9
                )

        if humanoid and contact:
            humanoid_stamp = int(humanoid.get("stamp_ns", 0))
            contact_stamp = int(contact.get("stamp_ns", 0))

            if humanoid_stamp > 0 and contact_stamp > 0:
                contact_skew_sec = (
                    abs(humanoid_stamp - contact_stamp) * 1.0e-9
                )

        reason = "ready"

        if not humanoid_ok:
            reason = humanoid_reason
        elif not floating_ok:
            reason = floating_reason
        elif not contact_ok:
            reason = contact_reason
        elif state_skew_sec > self.maximum_state_skew_sec:
            reason = (
                "HumanoidState/FloatingBaseState skew too large "
                f"({state_skew_sec:.6f} s)"
            )
        elif contact_skew_sec > self.maximum_contact_skew_sec:
            reason = (
                "HumanoidState/ContactState skew too large "
                f"({contact_skew_sec:.6f} s)"
            )

        wbc_input_ready = (
            model_state_valid
            and contact_ok
            and state_skew_sec <= self.maximum_state_skew_sec
            and contact_skew_sec <= self.maximum_contact_skew_sec
        )

        if wbc_input_ready:
            try:
                q, v = self._assemble_generalized_state(
                    humanoid,
                    floating,
                )
                self.last_q = q
                self.last_v = v
            except (KeyError, TypeError, ValueError, RuntimeError) as error:
                wbc_input_ready = False
                model_state_valid = False
                reason = f"generalized-state assembly failed: {error}"
                self.last_q = None
                self.last_v = None
        else:
            self.last_q = None
            self.last_v = None

        self.last_model_state_valid = model_state_valid
        self.last_contact_valid = contact_ok
        self.last_wbc_input_ready = wbc_input_ready
        self.last_reason = reason
        self.last_state_skew_sec = state_skew_sec
        self.last_contact_skew_sec = contact_skew_sec

        state_tuple = (
            model_state_valid,
            contact_ok,
            wbc_input_ready,
            reason,
        )

        if state_tuple != self._last_logged_state:
            self.get_logger().info(
                "WBC input state changed: "
                f"model_state_valid={model_state_valid} "
                f"contact_valid={contact_ok} "
                f"wbc_input_ready={wbc_input_ready} "
                f"reason={reason}"
            )
            self._last_logged_state = state_tuple

    def _publish_diagnostics(self) -> None:
        now = self.get_clock().now()

        if self.last_wbc_input_ready:
            level = DiagnosticStatus.OK
            summary = "WBC model state ready"
        elif self.last_model_state_valid or self.last_contact_valid:
            level = DiagnosticStatus.WARN
            summary = "WBC model state not ready"
        else:
            level = DiagnosticStatus.ERROR
            summary = "WBC model state invalid"

        values: Dict[str, object] = {
            "model_state_valid": self.last_model_state_valid,
            "contact_valid": self.last_contact_valid,
            "wbc_input_ready": self.last_wbc_input_ready,
            "command_output_enabled": False,
            "reason": self.last_reason,
            "pinocchio_nq": self.expected_nq,
            "pinocchio_nv": self.expected_nv,
            "state_skew_sec": self.last_state_skew_sec,
            "contact_skew_sec": self.last_contact_skew_sec,
            "q_available": self.last_q is not None,
            "v_available": self.last_v is not None,
            "q_length": len(self.last_q) if self.last_q is not None else 0,
            "v_length": len(self.last_v) if self.last_v is not None else 0,
            "command_authority": "none",
        }

        array = _diagnostic_array(
            now.to_msg(),
            level,
            summary,
            values,
        )

        self.model_diagnostics_publisher.publish(array)

        if self.standard_diagnostics_publisher is not None:
            self.standard_diagnostics_publisher.publish(array)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = WbcRuntimeStateAdapterNode()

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
