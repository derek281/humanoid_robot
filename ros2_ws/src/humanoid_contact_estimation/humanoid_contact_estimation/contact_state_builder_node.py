from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from math import acos, cos, isfinite, sin
from pathlib import Path
from typing import Any, Optional
import xml.etree.ElementTree as ET

import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from humanoid_control_msgs.msg import ContactState, HumanoidState
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from std_srvs.srv import Trigger


class FootState(IntEnum):
    UNKNOWN = 0
    RELEASED = 1
    CONTACT = 2


class Evidence(IntEnum):
    INVALID = -1
    AMBIGUOUS = 0
    RELEASE = 1
    CONTACT = 2


class FreeFallState(IntEnum):
    INACTIVE = 0
    ENTRY_CANDIDATE = 1
    CONFIRMED = 2
    EXIT_CANDIDATE = 3
    INVALID = 4


@dataclass
class FootMachine:
    state: FootState = FootState.UNKNOWN
    candidate: Optional[FootState] = None
    candidate_start_ns: Optional[int] = None
    candidate_samples: int = 0
    state_start_ns: Optional[int] = None

    def clear_candidate(self) -> None:
        self.candidate = None
        self.candidate_start_ns = None
        self.candidate_samples = 0

    def reset(self) -> None:
        self.state = FootState.UNKNOWN
        self.state_start_ns = None
        self.clear_candidate()

    def update(
        self,
        evidence: Evidence,
        stamp_ns: int,
        contact_persistence_ns: int,
        release_persistence_ns: int,
    ) -> None:
        if evidence is Evidence.INVALID:
            self.reset()
            return

        if evidence is Evidence.AMBIGUOUS:
            self.clear_candidate()
            return

        target = FootState.CONTACT if evidence is Evidence.CONTACT else FootState.RELEASED

        if self.state is target:
            self.clear_candidate()
            return

        if self.candidate is not target or self.candidate_start_ns is None:
            self.candidate = target
            self.candidate_start_ns = stamp_ns
            self.candidate_samples = 1
            return

        self.candidate_samples += 1
        required_ns = (
            contact_persistence_ns
            if target is FootState.CONTACT
            else release_persistence_ns
        )
        age_ns = stamp_ns - self.candidate_start_ns

        if age_ns >= required_ns and self.candidate_samples >= 2:
            self.state = target
            self.state_start_ns = stamp_ns
            self.clear_candidate()

    def candidate_age_sec(self, stamp_ns: int) -> float:
        if self.candidate_start_ns is None:
            return 0.0
        return max(0.0, (stamp_ns - self.candidate_start_ns) / 1e9)


@dataclass
class FreeFallMachine:
    state: FreeFallState = FreeFallState.INACTIVE
    candidate_start_ns: Optional[int] = None
    candidate_samples: int = 0

    def clear_candidate(self) -> None:
        self.candidate_start_ns = None
        self.candidate_samples = 0

    def reset(self) -> None:
        self.state = FreeFallState.INACTIVE
        self.clear_candidate()

    def invalidate(self) -> None:
        self.state = FreeFallState.INVALID
        self.clear_candidate()

    def update(
        self,
        norm_mps2: float,
        stamp_ns: int,
        entry_max: float,
        exit_min: float,
        entry_ns: int,
        exit_ns: int,
    ) -> None:
        if not isfinite(norm_mps2):
            self.invalidate()
            return

        entry = norm_mps2 <= entry_max
        exit_ = norm_mps2 >= exit_min

        if self.state is FreeFallState.INVALID:
            self.state = FreeFallState.INACTIVE

        if self.state in (FreeFallState.INACTIVE, FreeFallState.ENTRY_CANDIDATE):
            if not entry:
                self.state = FreeFallState.INACTIVE
                self.clear_candidate()
                return

            if self.state is not FreeFallState.ENTRY_CANDIDATE or self.candidate_start_ns is None:
                self.state = FreeFallState.ENTRY_CANDIDATE
                self.candidate_start_ns = stamp_ns
                self.candidate_samples = 1
                return

            self.candidate_samples += 1
            if (
                stamp_ns - self.candidate_start_ns >= entry_ns
                and self.candidate_samples >= 2
            ):
                self.state = FreeFallState.CONFIRMED
                self.clear_candidate()
            return

        if self.state in (FreeFallState.CONFIRMED, FreeFallState.EXIT_CANDIDATE):
            if entry:
                self.state = FreeFallState.CONFIRMED
                self.clear_candidate()
                return

            if not exit_:
                self.clear_candidate()
                return

            if self.state is not FreeFallState.EXIT_CANDIDATE or self.candidate_start_ns is None:
                self.state = FreeFallState.EXIT_CANDIDATE
                self.candidate_start_ns = stamp_ns
                self.candidate_samples = 1
                return

            self.candidate_samples += 1
            if (
                stamp_ns - self.candidate_start_ns >= exit_ns
                and self.candidate_samples >= 2
            ):
                self.state = FreeFallState.INACTIVE
                self.clear_candidate()


@dataclass
class JointModel:
    name: str
    parent: str
    child: str
    joint_type: str
    xyz: np.ndarray
    rpy: np.ndarray
    axis: np.ndarray


class UrdfKinematics:
    def __init__(self, xml_text: str, root_link: str, left_sole: str, right_sole: str) -> None:
        root = ET.fromstring(xml_text)
        self.links = {link.attrib["name"] for link in root.findall("link")}
        self.child_to_joint: dict[str, JointModel] = {}

        for joint in root.findall("joint"):
            name = joint.attrib.get("name", "")
            joint_type = joint.attrib.get("type", "fixed")
            parent_el = joint.find("parent")
            child_el = joint.find("child")
            if parent_el is None or child_el is None:
                continue

            origin_el = joint.find("origin")
            origin_xyz = (
                origin_el.attrib.get("xyz", "0 0 0")
                if origin_el is not None
                else "0 0 0"
            )
            xyz = _parse_vec(origin_xyz)

            origin_rpy = (
                origin_el.attrib.get("rpy", "0 0 0")
                if origin_el is not None
                else "0 0 0"
            )
            rpy = _parse_vec(origin_rpy)

            axis_el = joint.find("axis")
            axis_xyz = (
                axis_el.attrib.get("xyz", "1 0 0")
                if axis_el is not None
                else "1 0 0"
            )
            axis = _parse_vec(axis_xyz)
            axis_norm = np.linalg.norm(axis)

            if axis_norm <= 1e-12:
                raise ValueError(f"Joint {name} has a zero axis")
            axis = axis / axis_norm

            model = JointModel(
                name=name,
                parent=parent_el.attrib["link"],
                child=child_el.attrib["link"],
                joint_type=joint_type,
                xyz=xyz,
                rpy=rpy,
                axis=axis,
            )
            self.child_to_joint[model.child] = model

        for link in (root_link, left_sole, right_sole):
            if link not in self.links:
                raise ValueError(f"Required link not found in URDF: {link}")

        self.root_link = root_link
        self.left_chain = self._chain_to(left_sole)
        self.right_chain = self._chain_to(right_sole)

    def _chain_to(self, target_link: str) -> list[JointModel]:
        chain: list[JointModel] = []
        current = target_link
        visited: set[str] = set()

        while current != self.root_link:
            if current in visited:
                raise ValueError(f"Kinematic loop while resolving {target_link}")
            visited.add(current)

            joint = self.child_to_joint.get(current)
            if joint is None:
                raise ValueError(
                    f"No chain from {self.root_link} to {target_link}; stopped at {current}"
                )
            chain.append(joint)
            current = joint.parent

        chain.reverse()
        return chain

    @staticmethod
    def _fk(chain: list[JointModel], q_by_name: dict[str, float]) -> np.ndarray:
        transform = np.eye(4, dtype=float)

        for joint in chain:
            transform = transform @ _transform_from_xyz_rpy(joint.xyz, joint.rpy)
            if joint.joint_type != "fixed" and joint.name not in q_by_name:
                raise ValueError(f"MODEL_JOINT_NOT_IN_STATE: {joint.name}")
            value = float(q_by_name.get(joint.name, 0.0))

            if joint.joint_type in ("revolute", "continuous"):
                transform = transform @ _rotation_transform(joint.axis, value)
            elif joint.joint_type == "prismatic":
                transform = transform @ _translation_transform(joint.axis * value)
            elif joint.joint_type != "fixed":
                raise ValueError(f"Unsupported joint type: {joint.joint_type}")

        if not np.all(np.isfinite(transform)):
            raise ValueError("Nonfinite forward-kinematic transform")
        return transform

    def sole_transforms(self, q_by_name: dict[str, float]) -> tuple[np.ndarray, np.ndarray]:
        return self._fk(self.left_chain, q_by_name), self._fk(self.right_chain, q_by_name)


def _parse_vec(text: str) -> np.ndarray:
    values = [float(value) for value in text.split()]
    if len(values) != 3 or not all(isfinite(value) for value in values):
        raise ValueError(f"Invalid 3-vector: {text}")
    return np.asarray(values, dtype=float)


def _rpy_matrix(rpy: np.ndarray) -> np.ndarray:
    roll, pitch, yaw = (float(value) for value in rpy)
    cr, sr = cos(roll), sin(roll)
    cp, sp = cos(pitch), sin(pitch)
    cy, sy = cos(yaw), sin(yaw)
    rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]], dtype=float)
    ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]], dtype=float)
    rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]], dtype=float)
    return rz @ ry @ rx


def _transform_from_xyz_rpy(xyz: np.ndarray, rpy: np.ndarray) -> np.ndarray:
    transform = np.eye(4, dtype=float)
    transform[:3, :3] = _rpy_matrix(rpy)
    transform[:3, 3] = xyz
    return transform


def _rotation_transform(axis: np.ndarray, angle: float) -> np.ndarray:
    x, y, z = (float(value) for value in axis)
    c, s = cos(angle), sin(angle)
    one_c = 1.0 - c
    rotation = np.array(
        [
            [c + x * x * one_c, x * y * one_c - z * s, x * z * one_c + y * s],
            [y * x * one_c + z * s, c + y * y * one_c, y * z * one_c - x * s],
            [z * x * one_c - y * s, z * y * one_c + x * s, c + z * z * one_c],
        ],
        dtype=float,
    )
    transform = np.eye(4, dtype=float)
    transform[:3, :3] = rotation
    return transform


def _translation_transform(xyz: np.ndarray) -> np.ndarray:
    transform = np.eye(4, dtype=float)
    transform[:3, 3] = xyz
    return transform


def _rotation_speed(previous: np.ndarray, current: np.ndarray, dt: float) -> float:
    relative = previous.T @ current
    cosine = max(-1.0, min(1.0, (float(np.trace(relative)) - 1.0) / 2.0))
    return acos(cosine) / dt


def _stamp_to_ns(stamp: Any) -> int:
    return int(stamp.sec) * 1_000_000_000 + int(stamp.nanosec)


def _first_attr(obj: Any, names: tuple[str, ...]) -> Any:
    for name in names:
        if hasattr(obj, name):
            return getattr(obj, name)
    return None


def _set_any(obj: Any, names: tuple[str, ...], value: Any) -> bool:
    for name in names:
        if not hasattr(obj, name):
            continue
        try:
            setattr(obj, name, value)
            return True
        except (TypeError, ValueError, AttributeError):
            continue
    return False


def _quaternion_roll_pitch(quaternion: Any) -> tuple[float, float]:
    values = np.array(
        [
            float(quaternion.x),
            float(quaternion.y),
            float(quaternion.z),
            float(quaternion.w),
        ],
        dtype=float,
    )
    if not np.all(np.isfinite(values)):
        raise ValueError("NONFINITE_IMU_ORIENTATION")
    norm = float(np.linalg.norm(values))
    if norm <= 1e-12:
        raise ValueError("INVALID_IMU_ORIENTATION")
    x, y, z, w = (float(value) for value in (values / norm))

    sinr_cosp = 2.0 * (w * x + y * z)
    cosr_cosp = 1.0 - 2.0 * (x * x + y * y)
    roll = float(np.arctan2(sinr_cosp, cosr_cosp))

    sinp = 2.0 * (w * y - z * x)
    pitch = float(np.arcsin(np.clip(sinp, -1.0, 1.0)))
    return roll, pitch


def _assign_stamp(stamp: Any, stamp_ns: Optional[int]) -> None:
    value = max(0, int(stamp_ns or 0))
    stamp.sec = value // 1_000_000_000
    stamp.nanosec = value % 1_000_000_000


class ContactStateBuilderNode(Node):
    def __init__(self) -> None:
        super().__init__("contact_state_builder_node")
        self._group = MutuallyExclusiveCallbackGroup()
        self._declare_parameters()

        self._left = FootMachine()
        self._right = FootMachine()
        self._free_fall = FreeFallMachine()
        self._sequence = 0
        self._reset_count = 0
        self._last_received_stamp_ns: Optional[int] = None
        self._last_accepted_stamp_ns: Optional[int] = None
        self._last_callback_steady_ns: Optional[int] = None
        self._last_ros_ns: Optional[int] = None
        self._last_ros_progress_steady_ns: Optional[int] = None
        self._last_invalid_publish_steady_ns: Optional[int] = None
        self._last_status = "WAITING_FOR_INPUT"
        self._last_valid = False
        self._previous_left_transform: Optional[np.ndarray] = None
        self._previous_right_transform: Optional[np.ndarray] = None
        self._previous_motion_stamp_ns: Optional[int] = None
        self._last_up = np.array([0.0, 0.0, 1.0], dtype=float)
        self._support_plane: Optional[float] = None
        self._support_mode_value = 0
        self._support_mode_start_ns: Optional[int] = None

        self._model: Optional[UrdfKinematics] = None
        self._model_error = ""
        self._load_model()

        input_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=5,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )
        output_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self._publisher = self.create_publisher(
            ContactState,
            str(self.get_parameter("output_topic").value),
            output_qos,
        )
        self._diagnostics = self.create_publisher(
            DiagnosticArray,
            "/diagnostics",
            output_qos,
        )
        self._subscription = self.create_subscription(
            HumanoidState,
            str(self.get_parameter("input_topic").value),
            self._on_state,
            input_qos,
            callback_group=self._group,
        )
        self._reset_service = self.create_service(
            Trigger,
            "~/reset",
            self._on_reset,
            callback_group=self._group,
        )

        watchdog_hz = float(self.get_parameter("watchdog_hz").value)
        diagnostics_hz = float(self.get_parameter("diagnostics_hz").value)
        self._watchdog = self.create_timer(
            1.0 / watchdog_hz,
            self._on_watchdog,
            callback_group=self._group,
        )
        self._diagnostic_timer = self.create_timer(
            1.0 / diagnostics_hz,
            self._publish_diagnostics,
            callback_group=self._group,
        )

        self._publish_invalid("WAITING_FOR_INPUT", force=True)

    def _declare_parameters(self) -> None:
        self.declare_parameter("input_topic", "/humanoid/state/synchronized")
        self.declare_parameter("output_topic", "/humanoid/state/contact")
        self.declare_parameter("robot_description", "")
        self.declare_parameter("robot_description_file", "")
        self.declare_parameter("root_link", "")
        self.declare_parameter("left_sole_link", "")
        self.declare_parameter("right_sole_link", "")
        self.declare_parameter("required_joint_names", [""])
        self.declare_parameter("required_joint_count", 25)
        self.declare_parameter("left_leg_joint_names", [""])
        self.declare_parameter("right_leg_joint_names", [""])
        self.declare_parameter("leg_stationary_speed_max_radps", 0.05)
        self.declare_parameter("imu_to_root_rpy", [0.0, 0.0, 0.0])
        self.declare_parameter("allow_root_up_fallback", True)
        self.declare_parameter("gravity_direction_min_mps2", 4.0)
        self.declare_parameter("bootstrap_reference_enabled", False)
        self.declare_parameter("bootstrap_support_plane_offset_m", 0.0)
        self.declare_parameter("contact_position_enter_m", 0.005)
        self.declare_parameter("release_position_enter_m", 0.020)
        self.declare_parameter("linear_contact_max_mps", 0.020)
        self.declare_parameter("linear_release_min_mps", 0.080)
        self.declare_parameter("angular_contact_max_radps", 0.10)
        self.declare_parameter("angular_release_min_radps", 0.50)
        self.declare_parameter("foot_contact_entry_persistence_sec", 0.040)
        self.declare_parameter("foot_release_entry_persistence_sec", 0.030)
        self.declare_parameter("free_fall_entry_accel_max_mps2", 2.0)
        self.declare_parameter("free_fall_exit_accel_min_mps2", 4.0)
        self.declare_parameter("free_fall_entry_persistence_sec", 0.020)
        self.declare_parameter("free_fall_exit_persistence_sec", 0.100)
        self.declare_parameter("maximum_source_age_sec", 0.100)
        self.declare_parameter("callback_timeout_sec", 0.200)
        self.declare_parameter("maximum_input_gap_sec", 0.050)
        self.declare_parameter("future_stamp_tolerance_sec", 0.005)
        self.declare_parameter("clock_stall_timeout_sec", 0.250)
        self.declare_parameter("watchdog_hz", 20.0)
        self.declare_parameter("diagnostics_hz", 1.0)
        self.declare_parameter("invalid_heartbeat_hz", 10.0)

    def _load_model(self) -> None:
        xml_text = str(self.get_parameter("robot_description").value)
        file_name = str(self.get_parameter("robot_description_file").value)

        if not xml_text and file_name:
            try:
                xml_text = Path(file_name).expanduser().read_text(encoding="utf-8")
            except OSError as exc:
                self._model_error = f"ROBOT_DESCRIPTION_FILE_ERROR: {exc}"
                return

        root_link = str(self.get_parameter("root_link").value)
        left_sole = str(self.get_parameter("left_sole_link").value)
        right_sole = str(self.get_parameter("right_sole_link").value)

        if not xml_text or not root_link or not left_sole or not right_sole:
            self._model_error = "ROBOT_MODEL_CONFIGURATION_INCOMPLETE"
            return

        try:
            self._model = UrdfKinematics(xml_text, root_link, left_sole, right_sole)
            self._model_error = ""
        except (ET.ParseError, ValueError) as exc:
            self._model = None
            self._model_error = f"ROBOT_MODEL_INVALID: {exc}"

    def _on_reset(self, request: Trigger.Request, response: Trigger.Response) -> Trigger.Response:
        del request
        self._left.reset()
        self._right.reset()
        self._free_fall.reset()
        self._support_plane = None
        self._support_mode_start_ns = None
        self._previous_left_transform = None
        self._previous_right_transform = None
        self._previous_motion_stamp_ns = None
        self._last_received_stamp_ns = None
        self._last_accepted_stamp_ns = None
        self._last_callback_steady_ns = None
        self._last_valid = False
        self._reset_count += 1
        self._publish_invalid("RESET_COMPLETE_WAITING_FOR_INPUT", force=True)
        response.success = True
        response.message = "Contact estimator reset complete; reacquisition required."
        return response

    def _extract_joint_data(
        self,
        msg: HumanoidState,
    ) -> tuple[list[str], list[float], list[float]]:
        joint_container = _first_attr(msg, ("joint_state", "joints")) or msg
        names = _first_attr(joint_container, ("joint_names", "name", "names"))
        positions = _first_attr(joint_container, ("joint_positions", "position", "positions"))
        velocities = _first_attr(joint_container, ("joint_velocities", "velocity", "velocities"))
        if names is None or positions is None or velocities is None:
            raise ValueError("JOINT_FIELDS_MISSING")
        return list(names), [float(v) for v in positions], [float(v) for v in velocities]

    def _extract_imu(
        self,
        msg: HumanoidState,
    ) -> tuple[np.ndarray, np.ndarray, Any]:
        imu = _first_attr(msg, ("pelvis_imu", "imu", "base_imu"))
        if imu is None:
            imu = msg

        acceleration = _first_attr(
            imu,
            (
                "pelvis_linear_acceleration",
                "linear_acceleration",
                "specific_force",
            ),
        )
        angular_velocity = _first_attr(
            imu,
            ("pelvis_angular_velocity", "angular_velocity"),
        )
        orientation = _first_attr(
            imu,
            ("pelvis_orientation", "orientation"),
        )
        if acceleration is None or angular_velocity is None or orientation is None:
            raise ValueError("IMU_FIELDS_MISSING")

        accel = np.array([acceleration.x, acceleration.y, acceleration.z], dtype=float)
        gyro = np.array([angular_velocity.x, angular_velocity.y, angular_velocity.z], dtype=float)
        if not np.all(np.isfinite(accel)) or not np.all(np.isfinite(gyro)):
            raise ValueError("NONFINITE_IMU_STATE")
        return accel, gyro, orientation

    def _leg_speed(
        self,
        names: list[str],
        velocities: list[float],
        parameter_name: str,
        side: str,
    ) -> float:
        configured = [
            str(name)
            for name in self.get_parameter(parameter_name).value
            if str(name)
        ]
        by_name = dict(zip(names, velocities))
        if configured:
            missing = [name for name in configured if name not in by_name]
            if missing:
                raise ValueError(f"MISSING_{side.upper()}_LEG_JOINTS: {missing}")
            return max(abs(float(by_name[name])) for name in configured)

        side_tokens = ("left", "l_") if side == "left" else ("right", "r_")
        joint_tokens = ("hip", "knee", "ankle")
        inferred = [
            abs(float(value))
            for name, value in zip(names, velocities)
            if any(token in name.lower() for token in side_tokens)
            and any(token in name.lower() for token in joint_tokens)
        ]
        return max(inferred) if inferred else 0.0

    def _validate_stamp(self, stamp_ns: int) -> Optional[str]:
        now_ns = self.get_clock().now().nanoseconds
        future_ns = int(float(self.get_parameter("future_stamp_tolerance_sec").value) * 1e9)
        max_age_ns = int(float(self.get_parameter("maximum_source_age_sec").value) * 1e9)
        max_gap_ns = int(float(self.get_parameter("maximum_input_gap_sec").value) * 1e9)

        if stamp_ns > now_ns + future_ns:
            return "SOURCE_TIME_IN_FUTURE"
        if now_ns - stamp_ns > max_age_ns:
            return "INPUT_STALE"

        if self._last_received_stamp_ns is not None:
            if stamp_ns < self._last_received_stamp_ns:
                self._clear_temporal_state()
                return "TIME_MOVED_BACKWARD"
            if stamp_ns == self._last_received_stamp_ns:
                return "DUPLICATE_SOURCE_STAMP"
            if stamp_ns - self._last_received_stamp_ns > max_gap_ns:
                self._clear_temporal_state()
                self._last_received_stamp_ns = stamp_ns
                return "SOURCE_TIME_GAP"

        self._last_received_stamp_ns = stamp_ns
        return None

    def _clear_temporal_state(self) -> None:
        self._left.reset()
        self._right.reset()
        self._free_fall.invalidate()
        self._support_plane = None
        self._support_mode_start_ns = None
        self._previous_left_transform = None
        self._previous_right_transform = None
        self._previous_motion_stamp_ns = None
        self._last_accepted_stamp_ns = None
        self._last_valid = False

    def _up_vector(self, accel_imu: np.ndarray) -> tuple[np.ndarray, float]:
        rpy = np.asarray(self.get_parameter("imu_to_root_rpy").value, dtype=float)
        if rpy.shape != (3,) or not np.all(np.isfinite(rpy)):
            raise ValueError("INVALID_IMU_TO_ROOT_RPY")
        accel_root = _rpy_matrix(rpy) @ accel_imu
        norm = float(np.linalg.norm(accel_root))
        if not isfinite(norm):
            raise ValueError("NONFINITE_SPECIFIC_FORCE_NORM")

        minimum = float(self.get_parameter("gravity_direction_min_mps2").value)
        if norm >= minimum:
            self._last_up = accel_root / norm
        elif not bool(self.get_parameter("allow_root_up_fallback").value):
            if self._free_fall.state is not FreeFallState.CONFIRMED:
                raise ValueError("UP_DIRECTION_UNAVAILABLE")

        return self._last_up, norm

    def _reference_plane(self, left_z: float, right_z: float) -> Optional[float]:
        contacts = []
        if self._left.state is FootState.CONTACT:
            contacts.append(left_z)
        if self._right.state is FootState.CONTACT:
            contacts.append(right_z)
        if contacts:
            self._support_plane = float(sum(contacts) / len(contacts))
        elif self._support_plane is None and bool(
            self.get_parameter("bootstrap_reference_enabled").value
        ):
            self._support_plane = float(
                self.get_parameter("bootstrap_support_plane_offset_m").value
            )
        return self._support_plane

    def _classify_foot(
        self,
        height: Optional[float],
        linear_speed: Optional[float],
        angular_speed: Optional[float],
    ) -> Evidence:
        if height is None or linear_speed is None or angular_speed is None:
            return Evidence.AMBIGUOUS
        if not all(isfinite(value) for value in (height, linear_speed, angular_speed)):
            return Evidence.INVALID

        h_contact = float(self.get_parameter("contact_position_enter_m").value)
        h_release = float(self.get_parameter("release_position_enter_m").value)
        v_contact = float(self.get_parameter("linear_contact_max_mps").value)
        v_release = float(self.get_parameter("linear_release_min_mps").value)
        w_contact = float(self.get_parameter("angular_contact_max_radps").value)
        w_release = float(self.get_parameter("angular_release_min_radps").value)

        if h_contact >= h_release or v_contact >= v_release or w_contact >= w_release:
            return Evidence.INVALID

        position_contact = height <= h_contact
        position_release = height >= h_release
        motion_stationary = linear_speed <= v_contact and angular_speed <= w_contact
        motion_release = linear_speed >= v_release

        if position_contact and motion_stationary:
            return Evidence.CONTACT
        if position_release and (motion_release or linear_speed > v_contact):
            return Evidence.RELEASE
        if position_contact and motion_release:
            return Evidence.AMBIGUOUS
        if position_release:
            return Evidence.RELEASE
        return Evidence.AMBIGUOUS

    def _on_state(self, msg: HumanoidState) -> None:
        self._last_callback_steady_ns = self._steady_now_ns()

        try:
            header = _first_attr(msg, ("header",))
            if header is None:
                raise ValueError("HEADER_MISSING")
            stamp_ns = _stamp_to_ns(header.stamp)

            stamp_fault = self._validate_stamp(stamp_ns)
            if stamp_fault == "DUPLICATE_SOURCE_STAMP":
                return
            if stamp_fault is not None:
                self._publish_invalid(stamp_fault, force=True)
                return

            if self._model is None:
                raise ValueError(self._model_error or "ROBOT_MODEL_INVALID")

            for flag_name, fault in (
                ("joint_state_valid", "JOINT_STATE_INVALID"),
                ("imu_valid", "IMU_STATE_INVALID"),
                ("synchronized", "INPUT_UNSYNCHRONIZED"),
            ):
                if hasattr(msg, flag_name) and not bool(getattr(msg, flag_name)):
                    raise ValueError(fault)

            if hasattr(msg, "source_skew_sec") and not isfinite(float(msg.source_skew_sec)):
                raise ValueError("NONFINITE_SOURCE_SKEW")

            names, positions, velocities = self._extract_joint_data(msg)
            if len(names) != len(positions) or len(names) != len(velocities):
                raise ValueError("JOINT_ARRAY_LENGTH_MISMATCH")
            if len(set(names)) != len(names):
                raise ValueError("DUPLICATE_JOINT_NAME")

            required_names = [
                str(name)
                for name in self.get_parameter("required_joint_names").value
                if str(name)
            ]
            required_count = int(self.get_parameter("required_joint_count").value)
            if required_names:
                missing = [name for name in required_names if name not in names]
                if missing:
                    raise ValueError(f"MISSING_REQUIRED_JOINTS: {missing}")
            elif len(names) != required_count:
                raise ValueError(
                    f"UNEXPECTED_JOINT_COUNT: expected {required_count}, received {len(names)}"
                )

            if not all(isfinite(value) for value in positions + velocities):
                raise ValueError("NONFINITE_JOINT_STATE")

            accel, gyro, orientation = self._extract_imu(msg)
            pelvis_roll, pelvis_pitch = _quaternion_roll_pitch(orientation)
            up, specific_force_norm = self._up_vector(accel)

            left_leg_speed = self._leg_speed(
                names, velocities, "left_leg_joint_names", "left"
            )
            right_leg_speed = self._leg_speed(
                names, velocities, "right_leg_joint_names", "right"
            )
            leg_stationary_limit = float(
                self.get_parameter("leg_stationary_speed_max_radps").value
            )
            pelvis_stationary = (
                float(np.linalg.norm(gyro))
                <= float(self.get_parameter("angular_contact_max_radps").value)
                and left_leg_speed <= leg_stationary_limit
                and right_leg_speed <= leg_stationary_limit
            )

            q_by_name = dict(zip(names, positions))
            left_transform, right_transform = self._model.sole_transforms(q_by_name)
            left_z = float(up @ left_transform[:3, 3])
            right_z = float(up @ right_transform[:3, 3])

            previous_free_fall_state = self._free_fall.state
            self._free_fall.update(
                specific_force_norm,
                stamp_ns,
                float(self.get_parameter("free_fall_entry_accel_max_mps2").value),
                float(self.get_parameter("free_fall_exit_accel_min_mps2").value),
                int(float(self.get_parameter("free_fall_entry_persistence_sec").value) * 1e9),
                int(float(self.get_parameter("free_fall_exit_persistence_sec").value) * 1e9),
            )

            if (
                previous_free_fall_state in (
                    FreeFallState.CONFIRMED,
                    FreeFallState.EXIT_CANDIDATE,
                )
                and self._free_fall.state is FreeFallState.INACTIVE
            ):
                self._left.reset()
                self._right.reset()
                self._support_plane = None

            left_speed: Optional[float] = None
            right_speed: Optional[float] = None
            left_angular: Optional[float] = None
            right_angular: Optional[float] = None

            if self._previous_motion_stamp_ns is not None:
                dt = (stamp_ns - self._previous_motion_stamp_ns) / 1e9
                if dt > 0.0:
                    if self._previous_left_transform is not None:
                        left_speed = float(
                            np.linalg.norm(
                                left_transform[:3, 3] - self._previous_left_transform[:3, 3]
                            )
                            / dt
                        )
                        left_angular = _rotation_speed(
                            self._previous_left_transform[:3, :3],
                            left_transform[:3, :3],
                            dt,
                        )
                    if self._previous_right_transform is not None:
                        right_speed = float(
                            np.linalg.norm(
                                right_transform[:3, 3] - self._previous_right_transform[:3, 3]
                            )
                            / dt
                        )
                        right_angular = _rotation_speed(
                            self._previous_right_transform[:3, :3],
                            right_transform[:3, :3],
                            dt,
                        )

            self._previous_left_transform = left_transform
            self._previous_right_transform = right_transform
            self._previous_motion_stamp_ns = stamp_ns

            plane = self._reference_plane(left_z, right_z)
            left_height = None if plane is None else left_z - plane
            right_height = None if plane is None else right_z - plane

            if self._free_fall.state is FreeFallState.CONFIRMED:
                left_evidence = Evidence.RELEASE
                right_evidence = Evidence.RELEASE
            else:
                left_evidence = self._classify_foot(left_height, left_speed, left_angular)
                right_evidence = self._classify_foot(right_height, right_speed, right_angular)

            contact_ns = int(
                float(self.get_parameter("foot_contact_entry_persistence_sec").value) * 1e9
            )
            release_ns = int(
                float(self.get_parameter("foot_release_entry_persistence_sec").value) * 1e9
            )
            self._left.update(left_evidence, stamp_ns, contact_ns, release_ns)
            self._right.update(right_evidence, stamp_ns, contact_ns, release_ns)

            if self._free_fall.state is FreeFallState.CONFIRMED:
                self._left.state = FootState.RELEASED
                self._right.state = FootState.RELEASED
                self._left.clear_candidate()
                self._right.clear_candidate()

            self._last_accepted_stamp_ns = stamp_ns
            self._last_valid = True
            self._publish_state(
                msg,
                stamp_ns,
                left_height,
                right_height,
                left_speed,
                right_speed,
                left_angular,
                right_angular,
                specific_force_norm,
                left_leg_speed,
                right_leg_speed,
                pelvis_roll,
                pelvis_pitch,
                pelvis_stationary,
            )
        except (ValueError, TypeError, KeyError, ET.ParseError) as exc:
            self._clear_temporal_state()
            self._publish_invalid(str(exc), force=True)
        except Exception as exc:  # Keep the node alive and fail closed.
            self.get_logger().error(f"Unhandled contact-estimator error: {exc}")
            self._clear_temporal_state()
            self._publish_invalid("UNHANDLED_ESTIMATOR_ERROR", force=True)

    def _support_mode(self) -> tuple[int, bool]:
        unknown = int(getattr(ContactState, "SUPPORT_UNKNOWN", 0))
        left_value = int(getattr(ContactState, "SUPPORT_LEFT", 1))
        right_value = int(getattr(ContactState, "SUPPORT_RIGHT", 2))
        double_value = int(getattr(ContactState, "SUPPORT_DOUBLE", 3))
        flight_value = int(getattr(ContactState, "SUPPORT_FLIGHT", 4))

        if self._left.state is FootState.UNKNOWN or self._right.state is FootState.UNKNOWN:
            return unknown, False
        if self._left.state is FootState.CONTACT and self._right.state is FootState.CONTACT:
            return double_value, True
        if self._left.state is FootState.CONTACT and self._right.state is FootState.RELEASED:
            return left_value, True
        if self._left.state is FootState.RELEASED and self._right.state is FootState.CONTACT:
            return right_value, True
        if self._left.state is FootState.RELEASED and self._right.state is FootState.RELEASED:
            return flight_value, True
        return unknown, False

    def _message_state_value(self, state: FootState) -> int:
        if state is FootState.CONTACT:
            return int(getattr(ContactState, "CONTACT_STATE_CONFIRMED", 2))
        if state is FootState.RELEASED:
            return int(getattr(ContactState, "CONTACT_STATE_RELEASED", 1))
        return int(getattr(ContactState, "CONTACT_STATE_UNKNOWN", 0))

    def _publish_state(
        self,
        source_msg: HumanoidState,
        stamp_ns: int,
        left_height: Optional[float],
        right_height: Optional[float],
        left_speed: Optional[float],
        right_speed: Optional[float],
        left_angular: Optional[float],
        right_angular: Optional[float],
        specific_force_norm: float,
        left_leg_speed: float,
        right_leg_speed: float,
        pelvis_roll: float,
        pelvis_pitch: float,
        pelvis_stationary: bool,
    ) -> None:
        output = ContactState()
        source_header = _first_attr(source_msg, ("header",))
        if hasattr(output, "header") and source_header is not None:
            output.header = source_header

        self._sequence += 1
        support_mode, estimate_valid = self._support_mode()
        if support_mode != self._support_mode_value or self._support_mode_start_ns is None:
            self._support_mode_start_ns = stamp_ns
        self._support_mode_value = support_mode
        support_age_sec = (
            max(0.0, (stamp_ns - self._support_mode_start_ns) / 1e9)
            if estimate_valid and self._support_mode_start_ns is not None
            else 0.0
        )

        if self._free_fall.state is FreeFallState.CONFIRMED:
            evidence_mode = int(getattr(ContactState, "EVIDENCE_FREE_FALL_OVERRIDE", 3))
            status_message = "FREE_FALL_OVERRIDE"
        elif support_mode == int(getattr(ContactState, "SUPPORT_DOUBLE", 3)):
            evidence_mode = int(
                getattr(ContactState, "EVIDENCE_STATIONARY_DOUBLE_SUPPORT", 1)
            )
            status_message = "OK_DOUBLE_SUPPORT"
        elif support_mode in (
            int(getattr(ContactState, "SUPPORT_LEFT", 1)),
            int(getattr(ContactState, "SUPPORT_RIGHT", 2)),
        ):
            evidence_mode = int(
                getattr(ContactState, "EVIDENCE_KINEMATIC_SINGLE_SUPPORT", 2)
            )
            status_message = "OK_SINGLE_SUPPORT"
        else:
            evidence_mode = int(getattr(ContactState, "EVIDENCE_NONE", 0))
            status_message = "ACQUIRING_SUPPORT"

        left_valid = self._left.state is not FootState.UNKNOWN
        right_valid = self._right.state is not FootState.UNKNOWN
        left_confidence = 0.75 if left_valid else 0.0
        right_confidence = 0.75 if right_valid else 0.0
        if self._free_fall.state is FreeFallState.CONFIRMED:
            left_confidence = right_confidence = 0.90
        support_confidence = min(left_confidence, right_confidence) if estimate_valid else 0.0

        _set_any(output, ("sequence", "seq"), int(self._sequence))
        if hasattr(output, "source_stamp"):
            _assign_stamp(output.source_stamp, stamp_ns)
        source_age_sec = max(
            0.0,
            (self.get_clock().now().nanoseconds - stamp_ns) / 1e9,
        )
        _set_any(output, ("source_age_sec",), float(source_age_sec))
        _set_any(output, ("support_state_age_sec",), float(support_age_sec))
        _set_any(output, ("left_leg_speed",), float(left_leg_speed))
        _set_any(output, ("right_leg_speed",), float(right_leg_speed))
        _set_any(output, ("pelvis_roll",), float(pelvis_roll))
        _set_any(output, ("pelvis_pitch",), float(pelvis_pitch))
        _set_any(output, ("pelvis_stationary",), bool(pelvis_stationary))
        _set_any(output, ("synchronized_inputs",), True)
        _set_any(
            output,
            ("candidate_sample_count",),
            int(max(self._left.candidate_samples, self._right.candidate_samples)),
        )
        _set_any(output, ("status_message",), status_message)
        _set_any(
            output,
            ("left_foot_state", "left_contact_state"),
            self._message_state_value(self._left.state),
        )
        _set_any(
            output,
            ("right_foot_state", "right_contact_state"),
            self._message_state_value(self._right.state),
        )
        _set_any(
            output,
            ("left_contact", "left_foot_contact"),
            self._left.state is FootState.CONTACT,
        )
        _set_any(
            output,
            ("right_contact", "right_foot_contact"),
            self._right.state is FootState.CONTACT,
        )
        _set_any(output, ("left_foot_valid", "left_contact_valid"), left_valid)
        _set_any(output, ("right_foot_valid", "right_contact_valid"), right_valid)
        _set_any(output, ("support_mode",), support_mode)
        _set_any(output, ("estimate_valid", "valid"), estimate_valid)
        _set_any(output, ("left_contact_confidence", "left_confidence"), float(left_confidence))
        _set_any(output, ("right_contact_confidence", "right_confidence"), float(right_confidence))
        _set_any(output, ("support_confidence",), float(support_confidence))
        _set_any(output, ("evidence_mode",), evidence_mode)
        left_height_value = (
            float(left_height)
            if left_height is not None
            else float("nan")
        )
        _set_any(
            output,
            ("left_sole_height_m",),
            left_height_value,
        )
        right_height_value = (
            float(right_height)
            if right_height is not None
            else float("nan")
        )
        _set_any(
            output,
            ("right_sole_height_m",),
            right_height_value,
        )
        left_speed_value = (
            float(left_speed)
            if left_speed is not None
            else float("nan")
        )
        _set_any(
            output,
            ("left_foot_linear_speed_mps",),
            left_speed_value,
        )
        right_speed_value = (
            float(right_speed)
            if right_speed is not None
            else float("nan")
        )
        _set_any(
            output,
            ("right_foot_linear_speed_mps",),
            right_speed_value,
        )
        left_angular_value = (
            float(left_angular)
            if left_angular is not None
            else float("nan")
        )
        _set_any(
            output,
            ("left_foot_angular_speed_radps",),
            left_angular_value,
        )
        right_angular_value = (
            float(right_angular)
            if right_angular is not None
            else float("nan")
        )
        _set_any(
            output,
            ("right_foot_angular_speed_radps",),
            right_angular_value,
        )
        _set_any(output, ("left_candidate_age_sec",), self._left.candidate_age_sec(stamp_ns))
        _set_any(output, ("right_candidate_age_sec",), self._right.candidate_age_sec(stamp_ns))
        _set_any(output, ("specific_force_norm_mps2",), float(specific_force_norm))

        unknown_state = int(getattr(ContactState, "CONTACT_STATE_UNKNOWN", 0))
        _set_any(output, ("left_hand_state",), unknown_state)
        _set_any(output, ("right_hand_state",), unknown_state)
        _set_any(output, ("left_hand_valid",), False)
        _set_any(output, ("right_hand_valid",), False)
        _set_any(output, ("left_hand_contact_confidence",), 0.0)
        _set_any(output, ("right_hand_contact_confidence",), 0.0)

        self._publisher.publish(output)
        self._last_status = status_message

    def _publish_invalid(self, status: str, force: bool = False) -> None:
        steady_now = self._steady_now_ns()
        heartbeat_hz = float(self.get_parameter("invalid_heartbeat_hz").value)
        minimum_interval_ns = int(1e9 / heartbeat_hz)

        if not force and self._last_invalid_publish_steady_ns is not None:
            if steady_now - self._last_invalid_publish_steady_ns < minimum_interval_ns:
                return

        output = ContactState()
        now_msg = self.get_clock().now().to_msg()
        if hasattr(output, "header"):
            output.header.stamp = now_msg

        self._sequence += 1
        unknown_state = int(getattr(ContactState, "CONTACT_STATE_UNKNOWN", 0))
        support_unknown = int(getattr(ContactState, "SUPPORT_UNKNOWN", 0))
        evidence_invalid = int(getattr(ContactState, "EVIDENCE_INVALID", 0))

        _set_any(output, ("sequence", "seq"), int(self._sequence))
        if hasattr(output, "source_stamp"):
            _assign_stamp(output.source_stamp, self._last_received_stamp_ns)
        source_age_sec = 0.0
        if self._last_received_stamp_ns is not None:
            source_age_sec = max(
                0.0,
                (self.get_clock().now().nanoseconds - self._last_received_stamp_ns) / 1e9,
            )
        _set_any(output, ("source_age_sec",), float(source_age_sec))
        _set_any(output, ("support_state_age_sec",), 0.0)
        _set_any(output, ("left_leg_speed",), 0.0)
        _set_any(output, ("right_leg_speed",), 0.0)
        _set_any(output, ("pelvis_roll",), 0.0)
        _set_any(output, ("pelvis_pitch",), 0.0)
        _set_any(output, ("pelvis_stationary",), False)
        _set_any(output, ("synchronized_inputs",), False)
        _set_any(output, ("candidate_sample_count",), 0)
        _set_any(output, ("status_message",), status)
        _set_any(output, ("left_foot_state", "left_contact_state"), unknown_state)
        _set_any(output, ("right_foot_state", "right_contact_state"), unknown_state)
        _set_any(output, ("left_contact", "left_foot_contact"), False)
        _set_any(output, ("right_contact", "right_foot_contact"), False)
        _set_any(output, ("left_foot_valid", "left_contact_valid"), False)
        _set_any(output, ("right_foot_valid", "right_contact_valid"), False)
        _set_any(output, ("support_mode",), support_unknown)
        _set_any(output, ("estimate_valid", "valid"), False)
        _set_any(output, ("left_contact_confidence", "left_confidence"), 0.0)
        _set_any(output, ("right_contact_confidence", "right_confidence"), 0.0)
        _set_any(output, ("support_confidence",), 0.0)
        _set_any(output, ("evidence_mode",), evidence_invalid)
        _set_any(output, ("left_hand_state",), unknown_state)
        _set_any(output, ("right_hand_state",), unknown_state)
        _set_any(output, ("left_hand_valid",), False)
        _set_any(output, ("right_hand_valid",), False)
        _set_any(output, ("left_hand_contact_confidence",), 0.0)
        _set_any(output, ("right_hand_contact_confidence",), 0.0)

        self._publisher.publish(output)
        self._last_invalid_publish_steady_ns = steady_now
        self._support_mode_start_ns = None
        self._support_mode_value = support_unknown
        self._last_status = status
        self._last_valid = False

    def _on_watchdog(self) -> None:
        steady_now = self._steady_now_ns()
        ros_now = self.get_clock().now().nanoseconds

        if self._last_ros_ns is None or ros_now != self._last_ros_ns:
            self._last_ros_ns = ros_now
            self._last_ros_progress_steady_ns = steady_now
        elif bool(self.get_parameter("use_sim_time").value):
            timeout_ns = int(float(self.get_parameter("clock_stall_timeout_sec").value) * 1e9)
            if (
                self._last_ros_progress_steady_ns is not None
                and steady_now - self._last_ros_progress_steady_ns > timeout_ns
            ):
                self._clear_temporal_state()
                self._publish_invalid("CLOCK_STALLED", force=False)
                return

        if self._last_callback_steady_ns is None:
            self._publish_invalid("WAITING_FOR_INPUT", force=False)
            return

        callback_timeout_ns = int(
            float(self.get_parameter("callback_timeout_sec").value) * 1e9
        )
        if steady_now - self._last_callback_steady_ns > callback_timeout_ns:
            self._clear_temporal_state()
            self._publish_invalid("INPUT_UNAVAILABLE", force=False)

    def _publish_diagnostics(self) -> None:
        msg = DiagnosticArray()
        msg.header.stamp = self.get_clock().now().to_msg()
        status = DiagnosticStatus()
        status.name = "humanoid_contact_estimation/contact_state_builder"
        status.hardware_id = "contact_state_builder"
        status.level = DiagnosticStatus.OK if self._last_valid else DiagnosticStatus.WARN
        status.message = self._last_status

        callback_age = -1.0
        if self._last_callback_steady_ns is not None:
            callback_age = max(
                0.0,
                (self._steady_now_ns() - self._last_callback_steady_ns) / 1e9,
            )

        values = {
            "input_received": self._last_callback_steady_ns is not None,
            "estimate_valid": self._last_valid,
            "current_status": self._last_status,
            "callback_age_sec": callback_age,
            "last_received_source_stamp_ns": self._last_received_stamp_ns or -1,
            "last_accepted_source_stamp_ns": self._last_accepted_stamp_ns or -1,
            "model_valid": self._model is not None,
            "model_error": self._model_error,
            "left_state": int(self._left.state),
            "right_state": int(self._right.state),
            "free_fall_state": int(self._free_fall.state),
            "support_mode": self._support_mode_value,
            "output_sequence": self._sequence,
            "reset_count": self._reset_count,
        }
        status.values = [KeyValue(key=str(key), value=str(value)) for key, value in values.items()]
        msg.status = [status]
        self._diagnostics.publish(msg)

    @staticmethod
    def _steady_now_ns() -> int:
        import time

        return time.monotonic_ns()


def main(args: Optional[list[str]] = None) -> None:
    rclpy.init(args=args)
    node = ContactStateBuilderNode()
    try:
        from rclpy.executors import SingleThreadedExecutor

        executor = SingleThreadedExecutor()
        executor.add_node(node)
        executor.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()

        # SIGINT may already have shut down the ROS context.
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
