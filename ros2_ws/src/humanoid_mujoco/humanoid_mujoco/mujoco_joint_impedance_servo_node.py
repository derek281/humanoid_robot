#!/usr/bin/env python3

from __future__ import annotations

"""MuJoCo joint impedance servo node for ASIMOV v1.

This node emulates the local joint-impedance behavior expected from an
ENCOS-style actuator interface.

The node:

- consumes safety-approved JointImpedanceCommand references;
- emulates the ENCOS local impedance servo for MuJoCo;
- publishes rated-limited effort to /safe_effort_controller/commands
  only when actuation_path_enabled is true.

The Layer-04 command safety gate remains the sole authority allowed to
forward an effort candidate to the safe effort controller.

The live candidate path is fail-safe by default:

    actuation_path_enabled = False
"""

import json
import math
import time
from pathlib import Path
from typing import Sequence

import rclpy
from ament_index_python.packages import get_package_share_directory
from humanoid_control_msgs.msg import JointImpedanceCommand
from humanoid_mujoco.asimov_v1_actuator_envelope import (
    load_actuator_contract,
)
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
    qos_profile_sensor_data,
)
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64MultiArray
from std_msgs.msg import String


def _all_finite(
    values: Sequence[float],
) -> bool:
    """Return True only when every value is finite."""

    return all(
        math.isfinite(float(value))
        for value in values
    )


def _clamp(
    value: float,
    limit: float,
) -> float:
    """Symmetrically clamp a scalar to +/-limit."""

    return max(
        -limit,
        min(limit, value),
    )


def _normalize_effort_limits(
    effort_limit_nm: float | Sequence[float],
    count: int,
) -> list[float]:
    """Normalize scalar/vector effort limits to one limit per joint."""

    if isinstance(
        effort_limit_nm,
        (int, float),
    ):
        limits = [
            float(effort_limit_nm)
            for _ in range(count)
        ]

    else:
        limits = [
            float(value)
            for value in effort_limit_nm
        ]

    if len(limits) != count:
        raise ValueError(
            "Effort-limit vector length does not "
            "match impedance vector length."
        )

    for value in limits:
        if (
            not math.isfinite(value)
            or value <= 0.0
        ):
            raise ValueError(
                "Every effort limit must be "
                "finite and positive."
            )

    return limits


def compute_joint_impedance_effort(
    measured_position: Sequence[float],
    measured_velocity: Sequence[float],
    desired_position: Sequence[float],
    desired_velocity: Sequence[float],
    kp: Sequence[float],
    kd: Sequence[float],
    feedforward_torque: Sequence[float],
    enabled: Sequence[bool],
    effort_limit_nm: float | Sequence[float],
) -> tuple[list[float], list[float], int]:
    """
    Calculate raw and rated-limited joint impedance effort.

    The implemented control law is:

        tau =
            Kp * (q_des - q)
            + Kd * (qdot_des - qdot)
            + tau_ff

    Disabled joints generate zero effort.

    Returns:
        raw_effort
        limited_effort
        saturation_count
    """

    vectors = (
        measured_position,
        measured_velocity,
        desired_position,
        desired_velocity,
        kp,
        kd,
        feedforward_torque,
        enabled,
    )

    lengths = {
        len(vector)
        for vector in vectors
    }

    if len(lengths) != 1:
        raise ValueError(
            "All impedance vectors must have equal length."
        )

    effort_limits = _normalize_effort_limits(
        effort_limit_nm,
        len(measured_position),
    )

    numeric_vectors = (
        measured_position,
        measured_velocity,
        desired_position,
        desired_velocity,
        kp,
        kd,
        feedforward_torque,
    )

    for vector in numeric_vectors:
        if not _all_finite(vector):
            raise ValueError(
                "Impedance vectors must contain finite values."
            )

    if any(
        float(value) < 0.0
        for value in kp
    ):
        raise ValueError(
            "All kp values must be non-negative."
        )

    if any(
        float(value) < 0.0
        for value in kd
    ):
        raise ValueError(
            "All kd values must be non-negative."
        )

    raw_effort: list[float] = []
    limited_effort: list[float] = []

    saturation_count = 0

    for index in range(
        len(measured_position)
    ):
        if not bool(enabled[index]):
            raw = 0.0

        else:
            position_error = (
                float(desired_position[index])
                - float(measured_position[index])
            )

            velocity_error = (
                float(desired_velocity[index])
                - float(measured_velocity[index])
            )

            raw = (
                float(kp[index])
                * position_error
                + float(kd[index])
                * velocity_error
                + float(feedforward_torque[index])
            )

        limited = _clamp(
            raw,
            effort_limits[index],
        )

        if not math.isclose(
            raw,
            limited,
            rel_tol=0.0,
            abs_tol=1.0e-12,
        ):
            saturation_count += 1

        raw_effort.append(
            raw
        )

        limited_effort.append(
            limited
        )

    return (
        raw_effort,
        limited_effort,
        saturation_count,
    )


class MujocoJointImpedanceServoNode(Node):
    """
    ASIMOV v1 MuJoCo joint-impedance servo.

    Always publishes:

        /humanoid/mujoco/impedance_effort_dry_run

    When actuation_path_enabled=True, additionally publishes:

        /safe_effort_controller/commands

    The input impedance reference is already safety-approved by the
    NanoPC-side command_safety_gate_node before reaching this node.

    This node emulates the ENCOS local impedance servo for MuJoCo.
    """

    def __init__(
        self,
    ) -> None:
        super().__init__(
            "mujoco_joint_impedance_servo_node"
        )

        self._declare_parameters()
        self._load_parameters()
        self._validate_parameters()
        self._load_actuator_contract()

        self._joint_state_message: (
            JointState | None
        ) = None

        self._joint_state_receive_sec: (
            float | None
        ) = None

        #
        # ROS timestamp carried by the latest JointState message.
        #
        # In simulation this is the authoritative freshness clock: when
        # MuJoCo is paused, ROS simulation time also stops, so a valid
        # state does not become falsely stale merely because wall time
        # continues to pass.
        #
        # Real hardware continues to use _joint_state_receive_sec and
        # time.monotonic() as the fail-safe watchdog clock.
        #
        self._joint_state_stamp_ns: (
            int | None
        ) = None

        self._command_message: (
            JointImpedanceCommand | None
        ) = None

        self._command_receive_sec: (
            float | None
        ) = None

        #
        # State input
        #
        self._joint_state_subscription = (
            self.create_subscription(
                JointState,
                self._joint_state_topic,
                self._on_joint_state,
                qos_profile_sensor_data,
            )
        )

        #
        # Impedance-reference input
        #
        command_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self._command_subscription = (
            self.create_subscription(
                JointImpedanceCommand,
                self._command_topic,
                self._on_command,
                command_qos,
            )
        )

        #
        # Effort/status output QoS
        #
        output_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        #
        # Dry-run output always exists.
        #
        self._dry_run_publisher = (
            self.create_publisher(
                Float64MultiArray,
                self._dry_run_effort_topic,
                output_qos,
            )
        )

        #
        # Final MuJoCo actuator-effort publisher is intentionally absent
        # unless actuation_path_enabled=True at node startup.
        #
        self._actuator_effort_publisher = None

        if self._actuation_path_enabled:
            self._actuator_effort_publisher = (
                self.create_publisher(
                    Float64MultiArray,
                    self._actuator_effort_topic,
                    output_qos,
                )
            )

        #
        # Diagnostic/status output.
        #
        self._status_publisher = (
            self.create_publisher(
                String,
                self._status_topic,
                output_qos,
            )
        )

        #
        # ENCOS-equivalent local impedance loop.
        #
        self._timer = self.create_timer(
            1.0 / self._control_rate_hz,
            self._control_tick,
        )

        self.get_logger().info(
            "MuJoCo joint impedance servo started: "
            f"rate={self._control_rate_hz:.1f} Hz, "
            f"joints={len(self._joint_names)}, "
            "torque_policy="
            f"{self._torque_limit_policy.upper()}, "
            "rated_limit_range="
            f"[{min(self._rated_effort_limits_nm):.3f}, "
            f"{max(self._rated_effort_limits_nm):.3f}] Nm, "
            "peak_operation=DISABLED, "
            "actuation_path_enabled="
            f"{self._actuation_path_enabled}."
        )

        if self._actuation_path_enabled:
            self.get_logger().warning(
                "MuJoCo actuator output is ENABLED. "
                "Rated-limited impedance effort will be published to "
                f"{self._actuator_effort_topic}."
            )

        else:
            self.get_logger().warning(
                "MuJoCo actuator output is DISABLED. "
                "The node remains dry-run only."
            )

    def _declare_parameters(
        self,
    ) -> None:
        self.declare_parameter(
            "control_rate_hz",
            250.0,
        )

        self.declare_parameter(
            "joint_state_topic",
            "/joint_states",
        )

        self.declare_parameter(
            "command_topic",
            (
                "/humanoid/mujoco/"
                "joint_impedance_command"
            ),
        )

        self.declare_parameter(
            "actuator_effort_topic",
            "/safe_effort_controller/commands",
        )

        self.declare_parameter(
            "actuation_path_enabled",
            False,
        )

        self.declare_parameter(
            "dry_run_effort_topic",
            (
                "/humanoid/mujoco/"
                "impedance_effort_dry_run"
            ),
        )

        self.declare_parameter(
            "status_topic",
            (
                "/humanoid/mujoco/"
                "impedance_servo_status"
            ),
        )

        self.declare_parameter(
            "joint_state_timeout_sec",
            0.10,
        )

        self.declare_parameter(
            "command_timeout_sec",
            0.10,
        )

        self.declare_parameter(
            "expected_joint_count",
            23,
        )

        self.declare_parameter(
            "actuator_contract_file",
            (
                "asimov_v1_"
                "actuator_dynamics_contract.yaml"
            ),
        )

        self.declare_parameter(
            "torque_limit_policy",
            "rated_only",
        )

        self.declare_parameter(
            "joint_names",
            Parameter.Type.STRING_ARRAY,
        )

        self.declare_parameter(
            "joint_reference_position_rad",
            Parameter.Type.DOUBLE_ARRAY,
        )

    def _load_parameters(
        self,
    ) -> None:
        self._control_rate_hz = float(
            self.get_parameter(
                "control_rate_hz"
            ).value
        )

        self._joint_state_topic = str(
            self.get_parameter(
                "joint_state_topic"
            ).value
        )

        self._command_topic = str(
            self.get_parameter(
                "command_topic"
            ).value
        )

        self._actuator_effort_topic = str(
            self.get_parameter(
                "actuator_effort_topic"
            ).value
        )

        self._actuation_path_enabled = bool(
            self.get_parameter(
                "actuation_path_enabled"
            ).value
        )

        self._dry_run_effort_topic = str(
            self.get_parameter(
                "dry_run_effort_topic"
            ).value
        )

        self._status_topic = str(
            self.get_parameter(
                "status_topic"
            ).value
        )

        self._joint_state_timeout_sec = float(
            self.get_parameter(
                "joint_state_timeout_sec"
            ).value
        )

        self._command_timeout_sec = float(
            self.get_parameter(
                "command_timeout_sec"
            ).value
        )

        self._expected_joint_count = int(
            self.get_parameter(
                "expected_joint_count"
            ).value
        )

        self._actuator_contract_file = str(
            self.get_parameter(
                "actuator_contract_file"
            ).value
        )

        self._torque_limit_policy = str(
            self.get_parameter(
                "torque_limit_policy"
            ).value
        )

        self._joint_names = [
            str(name)
            for name in self.get_parameter(
                "joint_names"
            ).value
        ]

        self._joint_reference_position_rad = [
            float(value)
            for value in self.get_parameter(
                "joint_reference_position_rad"
            ).value
        ]

    def _validate_parameters(
        self,
    ) -> None:
        positive_values = {
            "control_rate_hz":
                self._control_rate_hz,

            "joint_state_timeout_sec":
                self._joint_state_timeout_sec,

            "command_timeout_sec":
                self._command_timeout_sec,
        }

        for (
            name,
            value,
        ) in positive_values.items():
            if (
                not math.isfinite(value)
                or value <= 0.0
            ):
                raise ValueError(
                    f"{name} must be finite and positive."
                )

        if self._expected_joint_count != 23:
            raise ValueError(
                "The ASIMOV MuJoCo impedance servo "
                "requires exactly 23 commanded joints."
            )

        #
        # The MuJoCo ENCOS-emulation backend may publish actuator effort
        # only to the configured ros2_control effort controller.
        #
        if (
            self._actuator_effort_topic
            != "/safe_effort_controller/commands"
        ):
            raise ValueError(
                "actuator_effort_topic must be "
                "/safe_effort_controller/commands."
            )

        if (
            self._torque_limit_policy
            != "rated_only"
        ):
            raise ValueError(
                "The MuJoCo impedance servo permits only "
                "torque_limit_policy='rated_only'."
            )

        if not self._actuator_contract_file.strip():
            raise ValueError(
                "actuator_contract_file "
                "must not be empty."
            )

        if (
            len(self._joint_names)
            != self._expected_joint_count
        ):
            raise ValueError(
                "joint_names length does not match "
                "expected_joint_count."
            )

        if (
            len(set(self._joint_names))
            != len(self._joint_names)
        ):
            raise ValueError(
                "joint_names contains duplicates."
            )

        #
        # The impedance command uses controller-relative joint
        # coordinates:
        #
        #     q_controller = q_physical - q_reference
        #
        # Therefore q_des=0 represents the compiled MJCF nominal
        # standing configuration.
        #
        if (
            len(self._joint_reference_position_rad)
            != self._expected_joint_count
        ):
            raise ValueError(
                "joint_reference_position_rad length "
                "does not match expected_joint_count."
            )

        if not _all_finite(
            self._joint_reference_position_rad
        ):
            raise ValueError(
                "joint_reference_position_rad must "
                "contain only finite values."
            )

        #
        # These remain logical/state-only joints in the present
        # 23-actuator MuJoCo model.
        #
        forbidden = {
            "left_wrist_yaw_joint",
            "right_wrist_yaw_joint",
        }

        overlap = forbidden.intersection(
            self._joint_names
        )

        if overlap:
            raise ValueError(
                "State-only MuJoCo wrist joints "
                "were incorrectly commanded: "
                f"{sorted(overlap)}"
            )

        #
        # Dry-run output must remain isolated.
        #
        if (
            self._dry_run_effort_topic
            == self._actuator_effort_topic
        ):
            raise ValueError(
                "Dry-run output must not use "
                "the actuator-controller command topic."
            )

        if (
            self._dry_run_effort_topic
            == "/safe_effort_controller/commands"
        ):
            raise ValueError(
                "Dry-run output must not use "
                "the actuator-controller command topic."
            )

    def _load_actuator_contract(
        self,
    ) -> None:
        """Load the ASIMOV v1 rated/peak actuator envelope."""

        contract_path = Path(
            self._actuator_contract_file
        ).expanduser()

        if not contract_path.is_absolute():
            package_share = Path(
                get_package_share_directory(
                    "humanoid_mujoco"
                )
            )

            contract_path = (
                package_share
                / "config"
                / contract_path
            )

        (
            self._actuator_specs,
            self._actuator_policy,
        ) = load_actuator_contract(
            contract_path,
            self._joint_names,
        )

        if (
            len(self._actuator_specs)
            != self._expected_joint_count
        ):
            raise ValueError(
                "Actuator contract returned an "
                "unexpected number of command-joint "
                "specifications."
            )

        contract_runtime_policy = str(
            self._actuator_policy.get(
                "runtime_torque_limit",
                "",
            )
        )

        if (
            contract_runtime_policy
            != self._torque_limit_policy
        ):
            raise ValueError(
                "Configured torque_limit_policy "
                "does not match the actuator contract "
                "runtime_torque_limit."
            )

        peak_policy = (
            self._actuator_policy.get(
                "peak_operation",
                {},
            )
        )

        self._peak_operation_allowed = bool(
            peak_policy.get(
                "allowed",
                False,
            )
        )

        if self._peak_operation_allowed:
            raise ValueError(
                "Peak operation must remain disabled."
            )

        self._rated_effort_limits_nm = [
            float(spec.rated_torque_nm)
            for spec in self._actuator_specs
        ]

        self._peak_effort_limits_nm = [
            float(spec.peak_torque_nm)
            for spec in self._actuator_specs
        ]

        for index, (
            rated,
            peak,
        ) in enumerate(
            zip(
                self._rated_effort_limits_nm,
                self._peak_effort_limits_nm,
            )
        ):
            if (
                not math.isfinite(rated)
                or rated <= 0.0
            ):
                raise ValueError(
                    f"{self._joint_names[index]} "
                    "has an invalid rated torque limit."
                )

            if (
                not math.isfinite(peak)
                or peak < rated
            ):
                raise ValueError(
                    f"{self._joint_names[index]} "
                    "has an invalid peak torque limit."
                )

        self.get_logger().info(
            "Loaded ASIMOV actuator contract: "
            f"{len(self._actuator_specs)} "
            "command joints, "
            "runtime_policy=RATED_ONLY, "
            "peak_operation=DISABLED."
        )

    def _on_joint_state(
        self,
        message: JointState,
    ) -> None:
        self._joint_state_message = message

        #
        # Always retain the steady-clock receive time. It remains the
        # authoritative watchdog source for real-hardware operation.
        #
        self._joint_state_receive_sec = (
            time.monotonic()
        )

        #
        # Also retain the message's ROS timestamp for simulation-time
        # freshness checks. A stamp of exactly zero is intentionally kept:
        # it is a legitimate timestamp at the start of a simulated clock.
        #
        self._joint_state_stamp_ns = (
            int(message.header.stamp.sec)
            * 1_000_000_000
            + int(message.header.stamp.nanosec)
        )

    def _on_command(
        self,
        message: JointImpedanceCommand,
    ) -> None:
        self._command_message = message

        self._command_receive_sec = (
            time.monotonic()
        )

    @staticmethod
    def _age(
        receive_time_sec: float | None,
        now_sec: float,
    ) -> float | None:
        if receive_time_sec is None:
            return None

        return max(
            0.0,
            now_sec - receive_time_sec,
        )

    def _joint_state_age_sec(
        self,
        now_monotonic_sec: float,
    ) -> float | None:
        """Return joint-state age in the correct clock domain.

        Simulation (use_sim_time=True):
            ROS simulation time - JointState.header.stamp

        Real hardware (use_sim_time=False):
            steady receive time based on time.monotonic()

        This prevents a paused MuJoCo simulation from creating a false
        JOINT_STATE_TIMEOUT while preserving the real-hardware fail-safe
        steady-clock watchdog.
        """

        use_sim_time = bool(
            self.get_parameter(
                "use_sim_time"
            ).value
        )

        if use_sim_time:
            if self._joint_state_stamp_ns is None:
                return None

            now_ros_ns = int(
                self.get_clock().now().nanoseconds
            )

            age_ns = (
                now_ros_ns
                - self._joint_state_stamp_ns
            )

            #
            # A negative age means ROS time jumped backwards relative to
            # the last state stamp (for example during a simulation reset).
            # Treat that old sample as stale/fail-safe until a state from
            # the new timeline arrives. Do not clamp it to zero, because
            # that could transiently authorize torque from pre-reset state.
            #
            if age_ns < 0:
                return float("inf")

            return (
                float(age_ns)
                / 1_000_000_000.0
            )

        return self._age(
            self._joint_state_receive_sec,
            now_monotonic_sec,
        )

    def _extract_joint_state(
        self,
    ) -> tuple[
        bool,
        str,
        list[float],
        list[float],
    ]:
        """
        Validate and reorder the latest JointState into the configured
        23-joint command order.
        """

        message = self._joint_state_message

        if message is None:
            return (
                False,
                "NO_JOINT_STATE",
                [],
                [],
            )

        names = list(
            message.name
        )

        if (
            len(names)
            != len(set(names))
        ):
            return (
                False,
                "JOINT_STATE_DUPLICATE_NAMES",
                [],
                [],
            )

        if (
            len(message.position)
            != len(names)
        ):
            return (
                False,
                "JOINT_STATE_POSITION_LENGTH_INVALID",
                [],
                [],
            )

        if (
            len(message.velocity)
            != len(names)
        ):
            return (
                False,
                "JOINT_STATE_VELOCITY_LENGTH_INVALID",
                [],
                [],
            )

        index_by_name = {
            name: index
            for index, name in enumerate(names)
        }

        missing = [
            name
            for name in self._joint_names
            if name not in index_by_name
        ]

        if missing:
            return (
                False,
                (
                    "JOINT_STATE_MISSING_REQUIRED_JOINTS:"
                    + ",".join(missing)
                ),
                [],
                [],
            )

        #
        # /joint_states carries physical MuJoCo joint coordinates.
        #
        # JointImpedanceCommand uses controller-relative coordinates,
        # where zero means the compiled/reference MJCF pose.
        #
        physical_position = [
            float(
                message.position[
                    index_by_name[name]
                ]
            )
            for name in self._joint_names
        ]

        position = [
            (
                physical_position[index]
                - self._joint_reference_position_rad[index]
            )
            for index in range(
                self._expected_joint_count
            )
        ]

        velocity = [
            float(
                message.velocity[
                    index_by_name[name]
                ]
            )
            for name in self._joint_names
        ]

        if (
            not _all_finite(position)
            or not _all_finite(velocity)
        ):
            return (
                False,
                "JOINT_STATE_NONFINITE",
                [],
                [],
            )

        return (
            True,
            "OK",
            position,
            velocity,
        )

    def _extract_command(
        self,
    ) -> tuple[
        bool,
        str,
        dict[str, list],
    ]:
        """
        Validate and reorder the latest JointImpedanceCommand into the
        configured 23-joint order.
        """

        message = self._command_message

        if message is None:
            return (
                False,
                "NO_IMPEDANCE_COMMAND",
                {},
            )

        names = list(
            message.joint_names
        )

        if (
            len(names)
            != self._expected_joint_count
        ):
            return (
                False,
                "COMMAND_JOINT_COUNT_INVALID",
                {},
            )

        if (
            len(names)
            != len(set(names))
        ):
            return (
                False,
                "COMMAND_DUPLICATE_JOINT_NAMES",
                {},
            )

        expected_set = set(
            self._joint_names
        )

        if set(names) != expected_set:
            return (
                False,
                "COMMAND_JOINT_SET_INVALID",
                {},
            )

        fields = {
            "desired_position":
                list(message.desired_position),

            "desired_velocity":
                list(message.desired_velocity),

            "feedforward_torque":
                list(message.feedforward_torque),

            "kp":
                list(message.kp),

            "kd":
                list(message.kd),

            "enabled":
                list(message.enabled),
        }

        for (
            field_name,
            values,
        ) in fields.items():
            if (
                len(values)
                != self._expected_joint_count
            ):
                return (
                    False,
                    (
                        "COMMAND_"
                        f"{field_name.upper()}"
                        "_LENGTH_INVALID"
                    ),
                    {},
                )

        numeric_fields = (
            "desired_position",
            "desired_velocity",
            "feedforward_torque",
            "kp",
            "kd",
        )

        for field_name in numeric_fields:
            if not _all_finite(
                fields[field_name]
            ):
                return (
                    False,
                    (
                        "COMMAND_"
                        f"{field_name.upper()}"
                        "_NONFINITE"
                    ),
                    {},
                )

        if any(
            float(value) < 0.0
            for value in fields["kp"]
        ):
            return (
                False,
                "COMMAND_KP_NEGATIVE",
                {},
            )

        if any(
            float(value) < 0.0
            for value in fields["kd"]
        ):
            return (
                False,
                "COMMAND_KD_NEGATIVE",
                {},
            )

        source_index = {
            name: index
            for index, name in enumerate(names)
        }

        reordered: dict[str, list] = {}

        for (
            field_name,
            values,
        ) in fields.items():
            reordered[field_name] = [
                values[
                    source_index[joint_name]
                ]
                for joint_name
                in self._joint_names
            ]

        return (
            True,
            "OK",
            reordered,
        )

    def _control_tick(
        self,
    ) -> None:
        now_sec = time.monotonic()

        state_age = self._joint_state_age_sec(
            now_sec
        )

        command_age = self._age(
            self._command_receive_sec,
            now_sec,
        )

        state_fresh = (
            state_age is not None
            and state_age
            <= self._joint_state_timeout_sec
        )

        command_fresh = (
            command_age is not None
            and command_age
            <= self._command_timeout_sec
        )

        (
            state_content_valid,
            state_reason,
            measured_position,
            measured_velocity,
        ) = self._extract_joint_state()

        (
            command_content_valid,
            command_reason,
            command,
        ) = self._extract_command()

        state_valid = (
            state_fresh
            and state_content_valid
        )

        command_valid = (
            command_fresh
            and command_content_valid
        )

        #
        # Produce explicit reason strings for freshness failures.
        #
        if state_age is None:
            effective_state_reason = (
                "NO_JOINT_STATE"
            )

        elif (
            state_age
            > self._joint_state_timeout_sec
        ):
            effective_state_reason = (
                "JOINT_STATE_TIMEOUT"
            )

        else:
            effective_state_reason = (
                state_reason
            )

        if command_age is None:
            effective_command_reason = (
                "NO_IMPEDANCE_COMMAND"
            )

        elif (
            command_age
            > self._command_timeout_sec
        ):
            effective_command_reason = (
                "COMMAND_TIMEOUT"
            )

        else:
            effective_command_reason = (
                command_reason
            )

        #
        # Safe zero baseline.
        #
        raw_effort = [
            0.0
            for _ in self._joint_names
        ]

        limited_effort = [
            0.0
            for _ in self._joint_names
        ]

        saturation_count = 0

        #
        # Calculate torque only with fresh, valid state and command.
        #
        if (
            state_valid
            and command_valid
        ):
            (
                raw_effort,
                limited_effort,
                saturation_count,
            ) = compute_joint_impedance_effort(
                measured_position,
                measured_velocity,
                command[
                    "desired_position"
                ],
                command[
                    "desired_velocity"
                ],
                command[
                    "kp"
                ],
                command[
                    "kd"
                ],
                command[
                    "feedforward_torque"
                ],
                command[
                    "enabled"
                ],
                self._rated_effort_limits_nm,
            )

            #
            # Preserve the existing status-mode name so current
            # validation tools remain compatible.
            #
            mode = "DRY_RUN_VALID"

        elif not state_valid:
            mode = (
                "WAITING_FOR_VALID_STATE"
            )

        else:
            mode = (
                "WAITING_FOR_VALID_COMMAND"
            )

        #
        # Always publish the calculated/zero result to the dry-run topic.
        #
        dry_run_output = (
            Float64MultiArray()
        )

        dry_run_output.data = list(
            limited_effort
        )

        self._dry_run_publisher.publish(
            dry_run_output
        )

        #
        # Optional final MuJoCo actuator output.
        #
        # Valid state + valid safe impedance command:
        #     rated-limited impedance torque.
        #
        # Invalid/stale state or command:
        #     explicit 23-element zero vector.
        #
        if (
            self._actuation_path_enabled
            and self._actuator_effort_publisher
            is not None
        ):
            actuator_output = Float64MultiArray()

            if (
                state_valid
                and command_valid
            ):
                actuator_output.data = list(
                    limited_effort
                )

            else:
                actuator_output.data = [
                    0.0
                    for _ in self._joint_names
                ]

            self._actuator_effort_publisher.publish(
                actuator_output
            )

        #
        # Diagnostics.
        #
        max_abs_raw = (
            max(
                abs(value)
                for value in raw_effort
            )
            if raw_effort
            else 0.0
        )

        max_abs_limited = (
            max(
                abs(value)
                for value in limited_effort
            )
            if limited_effort
            else 0.0
        )

        enabled_count = 0

        if command_valid:
            enabled_count = sum(
                bool(value)
                for value
                in command["enabled"]
            )

        payload = {
            "schema_version":
                3,

            "node":
                self.get_fully_qualified_name(),

            "mode":
                mode,

            "state_valid":
                state_valid,

            "state_reason":
                effective_state_reason,

            "joint_state_age_sec":
                state_age,

            "joint_state_freshness_clock":
                (
                    "ROS_TIME"
                    if bool(
                        self.get_parameter(
                            "use_sim_time"
                        ).value
                    )
                    else "STEADY_TIME"
                ),

            "command_valid":
                command_valid,

            "command_reason":
                effective_command_reason,

            "command_age_sec":
                command_age,

            "expected_joint_count":
                self._expected_joint_count,

            "enabled_joint_count":
                enabled_count,

            "actuator_contract_file":
                self._actuator_contract_file,

            "torque_limit_policy":
                self._torque_limit_policy,

            "peak_operation_allowed":
                self._peak_operation_allowed,

            "rated_limit_min_nm":
                min(
                    self._rated_effort_limits_nm
                ),

            "rated_limit_max_nm":
                max(
                    self._rated_effort_limits_nm
                ),

            "peak_limit_max_nm":
                max(
                    self._peak_effort_limits_nm
                ),

            "max_abs_raw_effort_nm":
                max_abs_raw,

            "max_abs_limited_effort_nm":
                max_abs_limited,

            "saturation_count":
                saturation_count,

            "actuation_path_enabled":
                self._actuation_path_enabled,

            "publishes_safe_effort_controller_commands":
                (
                    self._actuation_path_enabled
                    and self._actuator_effort_publisher
                    is not None
                ),

            "actuator_effort_topic":
                self._actuator_effort_topic,

            "dry_run_effort_topic":
                self._dry_run_effort_topic,
        }

        status = String()

        status.data = json.dumps(
            payload,
            separators=(",", ":"),
            sort_keys=True,
        )

        self._status_publisher.publish(
            status
        )


def main(
    args=None,
) -> None:
    rclpy.init(
        args=args
    )

    node: (
        MujocoJointImpedanceServoNode
        | None
    ) = None

    try:
        node = (
            MujocoJointImpedanceServoNode()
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
            node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
