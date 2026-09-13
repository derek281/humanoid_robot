#!/usr/bin/env python3

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from typing import Any
from typing import Optional

import rclpy
from rclpy.executors import ExternalShutdownException
from diagnostic_msgs.msg import DiagnosticArray
from diagnostic_msgs.msg import DiagnosticStatus
from diagnostic_msgs.msg import KeyValue
from humanoid_control_msgs.msg import HumanoidState
from humanoid_control_msgs.msg import JointImpedanceCommand
from humanoid_control_msgs.msg import PowerState
from rclpy.clock import Clock
from rclpy.clock import ClockType
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy
from rclpy.qos import HistoryPolicy
from rclpy.qos import QoSProfile
from rclpy.qos import ReliabilityPolicy
from std_msgs.msg import String
from std_srvs.srv import SetBool
from std_srvs.srv import Trigger


JOINT_LIMIT_STATUS_UNKNOWN = 0
JOINT_LIMIT_STATUS_OK = 1
JOINT_LIMIT_STATUS_WARNING = 2
JOINT_LIMIT_STATUS_VIOLATION = 3
JOINT_LIMIT_STATUS_INVALID = 4

EFFORT_LIMIT_STATUS_UNKNOWN = 0
EFFORT_LIMIT_STATUS_OK = 1
EFFORT_LIMIT_STATUS_WARNING = 2
EFFORT_LIMIT_STATUS_VIOLATION = 3
EFFORT_LIMIT_STATUS_INVALID = 4

THERMAL_STATUS_UNKNOWN = 0
THERMAL_STATUS_OK = 1
THERMAL_STATUS_WARNING = 2
THERMAL_STATUS_CRITICAL = 3
THERMAL_STATUS_INVALID = 4

ESTOP_STATUS_UNKNOWN = 0
ESTOP_STATUS_CLEAR = 1
ESTOP_STATUS_ACTIVE = 2
ESTOP_STATUS_RESET_REQUIRED = 3
ESTOP_STATUS_HARDWARE_FAULT = 4
ESTOP_STATUS_INVALID = 5

EXPECTED_ACTUATED_JOINTS = (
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
    "waist_yaw_joint",
    "neck_yaw_joint",
    "neck_pitch_joint",
    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",
    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
)


@dataclass
class InputSlot:
    timeout_sec: float
    message: Optional[Any] = None
    message_count: int = 0
    receive_time_sec: Optional[float] = None


@dataclass(frozen=True)
class GateResult:
    passed: bool
    reasons: list[str]


@dataclass(frozen=True)
class SafetySnapshot:
    state_results: dict[str, GateResult]
    candidate_result: GateResult
    state_preconditions_met: bool
    ready_for_authorization: bool
    candidate_publisher_count: int
    candidate_age_sec: Optional[float]


class CommandSafetyGateNode(Node):
    """Fail-closed Layer 04 command authorization gate.

    Layer 04-05 schema 9 defines command authorization from synchronized
    state, power, joint-limit, effort-limit, thermal, E-stop, and candidate
    command validation.

    Normal manual authorization remains fail-closed on synchronized state,
    power, joint-limit, effort-limit, thermal, E-stop, and candidate-command
    validation.

    A separate simulation-only force-authorization service is provided for
    controlled bootstrap/recovery testing. Forced authorization never bypasses
    E-stop supervision or candidate-command structural/freshness validation.

    The E-stop gate consumes only the authoritative supervisory status topic.
    It never resets physical E-stop hardware, closes a contactor, enables
    actuator power, or activates a controller.

    The current MuJoCo final command vector remains 23 elements.
    """

    MODE_DISARMED_READY = "DISARMED_READY"
    MODE_DISARMED_INHIBITED = "DISARMED_INHIBITED"
    MODE_ARMED_SAFE_REFERENCE = "ARMED_SAFE_REFERENCE"
    MODE_ARMED_FORCE_REFERENCE = "ARMED_FORCE_REFERENCE"
    MODE_FAULT_LATCHED = "FAULT_LATCHED"

    def __init__(self) -> None:
        super().__init__("command_safety_gate_node")

        self._declare_parameters()
        self._load_parameters()
        self._validate_parameters()

        self._steady_clock = Clock(
            clock_type=ClockType.STEADY_TIME
        )
        self._start_time_sec = self._steady_now_sec()

        self._state_inputs = {
            "synchronized_state": InputSlot(
                self._synchronized_state_timeout_sec
            ),
            "power_state": InputSlot(
                self._power_state_timeout_sec
            ),
        }

        self.declare_parameter(
            "shutdown_inhibit_status_topic",
            "/humanoid/safety/shutdown_inhibit_status",
        )

        self.declare_parameter(
            "shutdown_inhibit_status_timeout_sec",
            1.0,
        )

        self._shutdown_inhibit_status_topic = str(
            self.get_parameter(
                "shutdown_inhibit_status_topic"
            ).value
        )

        self._shutdown_inhibit_status_timeout_sec = float(
            self.get_parameter(
                "shutdown_inhibit_status_timeout_sec"
            ).value
        )

        self._shutdown_inhibit_status = InputSlot(
            self._shutdown_inhibit_status_timeout_sec
        )

        self._shutdown_inhibit_status_parse_error = ""

        self._joint_limit_status = InputSlot(
            self._joint_limit_status_timeout_sec
        )
        self._joint_limit_status_parse_error = ""

        self._effort_limit_status = InputSlot(
            self._effort_limit_status_timeout_sec
        )
        self._effort_limit_status_parse_error = ""

        self._thermal_status = InputSlot(
            self._thermal_status_timeout_sec
        )
        self._thermal_status_parse_error = ""

        self._estop_status = InputSlot(
            self._estop_status_timeout_sec
        )
        self._estop_status_parse_error = ""

        self._candidate_command = InputSlot(
            self._candidate_command_timeout_sec
        )

        self._command_authorized = False
        self._force_authorized = False
        self._fault_latched = False
        self._fault_reasons: list[str] = []
        self._authorization_sequence = 0
        self._output_sequence = 0

        self._create_interfaces()

        self.get_logger().warning(
            "Command safety gate started DISARMED. "
            "Normal authorization remains fail-closed on synchronized-state, "
            "power, joint-limit, effort-limit, thermal, E-stop, and candidate "
            "validation. Simulation-only force authorization may bypass the "
            "non-E-stop state/safety prerequisites, but never E-stop or "
            "candidate validation. Controller activation is never requested "
            "automatically."
        )

    def _declare_parameters(self) -> None:
        self.declare_parameter(
            "synchronized_state_topic",
            "/humanoid/state/synchronized",
        )
        self.declare_parameter(
            "power_state_topic",
            "/humanoid/state/power",
        )
        self.declare_parameter(
            "joint_limit_status_topic",
            "/humanoid/safety/joint_limit_status",
        )
        self.declare_parameter(
            "effort_limit_status_topic",
            "/humanoid/safety/effort_limit_status",
        )
        self.declare_parameter(
            "candidate_command_topic",
            "/humanoid/control/joint_impedance_candidate",
        )
        self.declare_parameter(
            "final_command_topic",
            "/humanoid/control/joint_impedance_safe",
        )
        self.declare_parameter(
            "status_topic",
            "/humanoid/safety/command_gate_status",
        )
        self.declare_parameter(
            "safety_profile",
            "production",
        )
        self.declare_parameter(
            "diagnostics_topic",
            "/diagnostics",
        )
        self.declare_parameter(
            "authorization_service",
            "/humanoid/safety/set_command_authorization",
        )
        self.declare_parameter(
            "force_authorization_service",
            "/humanoid/safety/set_force_command_authorization",
        )
        self.declare_parameter(
            "fault_reset_service",
            "/humanoid/safety/reset_faults",
        )

        self.declare_parameter(
            "publish_rate_hz",
            20.0,
        )

        self.declare_parameter(
            "impedance_reference_output_enabled",
            False,
        )

        self.declare_parameter(
            "synchronized_state_timeout_sec",
            1.0,
        )
        self.declare_parameter(
            "power_state_timeout_sec",
            5.0,
        )
        self.declare_parameter(
            "joint_limit_status_timeout_sec",
            1.0,
        )
        self.declare_parameter(
            "effort_limit_status_timeout_sec",
            1.0,
        )
        self.declare_parameter(
            "candidate_command_timeout_sec",
            1.0,
        )

        self.declare_parameter(
            "expected_candidate_size",
            23,
        )
        self.declare_parameter(
            "thermal_status_topic",
            "/humanoid/safety/thermal_status"
        )
        self.declare_parameter(
            "thermal_status_timeout_sec",
            5.0
        )
        self.declare_parameter(
            "estop_status_topic",
            "/humanoid/safety/estop_status"
        )
        self.declare_parameter(
            "estop_status_timeout_sec",
            1.0
        )
        self.declare_parameter(
            "candidate_effort_abs_limits_nm",
            [0.0] * 23,
        )

    def _load_parameters(self) -> None:
        self._synchronized_state_topic = str(
            self.get_parameter(
                "synchronized_state_topic"
            ).value
        )

        self._impedance_reference_output_enabled = bool(
            self.get_parameter(
                "impedance_reference_output_enabled"
            ).value
        )

        self._power_state_topic = str(
            self.get_parameter(
                "power_state_topic"
            ).value
        )

        self._safety_profile = str(
            self.get_parameter(
                "safety_profile"
            ).value
        ).strip().lower()

        if self._safety_profile not in {
            "production",
            "simulation",
        }:
            raise ValueError(
                "safety_profile must be "
                "'production' or 'simulation'."
            )

        self._joint_limit_status_topic = str(
            self.get_parameter(
                "joint_limit_status_topic"
            ).value
        )

        self._effort_limit_status_topic = str(
            self.get_parameter(
                "effort_limit_status_topic"
            ).value
        )

        self._thermal_status_topic = str(
            self.get_parameter(
                "thermal_status_topic"
            ).value
        )

        self._estop_status_topic = str(
            self.get_parameter(
                "estop_status_topic"
            ).value
        )

        self._candidate_command_topic = str(
            self.get_parameter(
                "candidate_command_topic"
            ).value
        )

        self._final_command_topic = str(
            self.get_parameter(
                "final_command_topic"
            ).value
        )

        self._status_topic = str(
            self.get_parameter(
                "status_topic"
            ).value
        )

        self._diagnostics_topic = str(
            self.get_parameter(
                "diagnostics_topic"
            ).value
        )

        self._authorization_service_name = str(
            self.get_parameter(
                "authorization_service"
            ).value
        )

        self._force_authorization_service_name = str(
            self.get_parameter(
                "force_authorization_service"
            ).value
        )

        self._fault_reset_service_name = str(
            self.get_parameter(
                "fault_reset_service"
            ).value
        )

        self._publish_rate_hz = float(
            self.get_parameter(
                "publish_rate_hz"
            ).value
        )

        self._synchronized_state_timeout_sec = float(
            self.get_parameter(
                "synchronized_state_timeout_sec"
            ).value
        )

        self._power_state_timeout_sec = float(
            self.get_parameter(
                "power_state_timeout_sec"
            ).value
        )

        self._joint_limit_status_timeout_sec = float(
            self.get_parameter(
                "joint_limit_status_timeout_sec"
            ).value
        )

        self._effort_limit_status_timeout_sec = float(
            self.get_parameter(
                "effort_limit_status_timeout_sec"
            ).value
        )

        self._thermal_status_timeout_sec = float(
            self.get_parameter(
                "thermal_status_timeout_sec"
            ).value
        )

        self._estop_status_timeout_sec = float(
            self.get_parameter(
                "estop_status_timeout_sec"
            ).value
        )

        self._candidate_command_timeout_sec = float(
            self.get_parameter(
                "candidate_command_timeout_sec"
            ).value
        )

        self._expected_candidate_size = int(
            self.get_parameter(
                "expected_candidate_size"
            ).value
        )

        self._candidate_effort_abs_limits_nm = [
            float(value)
            for value in self.get_parameter(
                "candidate_effort_abs_limits_nm"
            ).value
        ]

    def _validate_parameters(self) -> None:
        positive_values = {
            "publish_rate_hz":
                self._publish_rate_hz,
            "synchronized_state_timeout_sec":
                self._synchronized_state_timeout_sec,
            "power_state_timeout_sec":
                self._power_state_timeout_sec,
            "joint_limit_status_timeout_sec":
                self._joint_limit_status_timeout_sec,
            "effort_limit_status_timeout_sec":
                self._effort_limit_status_timeout_sec,
            "thermal_status_timeout_sec":
                self._thermal_status_timeout_sec,
            "estop_status_timeout_sec":
                self._estop_status_timeout_sec,
            "candidate_command_timeout_sec":
                self._candidate_command_timeout_sec,
        }

        for name, value in positive_values.items():
            if (
                not math.isfinite(value)
                or value <= 0.0
            ):
                raise ValueError(
                    f"{name} must be finite and positive"
                )

        if self._expected_candidate_size <= 0:
            raise ValueError(
                "expected_candidate_size must be positive"
            )

        if (
            len(
                self._candidate_effort_abs_limits_nm
            )
            != self._expected_candidate_size
        ):
            raise ValueError(
                "candidate_effort_abs_limits_nm must contain "
                f"{self._expected_candidate_size} values"
            )

        for index, limit in enumerate(
            self._candidate_effort_abs_limits_nm
        ):
            if (
                not math.isfinite(limit)
                or limit < 0.0
            ):
                raise ValueError(
                    f"Invalid effort limit at index {index}"
                )

    @staticmethod
    def _make_qos(
        *,
        depth: int,
        transient_local: bool = False,
    ) -> QoSProfile:
        return QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=depth,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=(
                DurabilityPolicy.TRANSIENT_LOCAL
                if transient_local
                else DurabilityPolicy.VOLATILE
            ),
        )

    def _create_interfaces(self) -> None:
        input_qos = self._make_qos(
            depth=10
        )

        output_qos = self._make_qos(
            depth=1
        )

        status_qos = self._make_qos(
            depth=1,
            transient_local=True,
        )

        self._synchronized_state_subscription = (
            self.create_subscription(
                HumanoidState,
                self._synchronized_state_topic,
                lambda message:
                    self._record_state_input(
                        "synchronized_state",
                        message,
                    ),
                input_qos,
            )
        )

        self._power_state_subscription = (
            self.create_subscription(
                PowerState,
                self._power_state_topic,
                lambda message:
                    self._record_state_input(
                        "power_state",
                        message,
                    ),
                input_qos,
            )
        )

        self._joint_limit_status_subscription = (
            self.create_subscription(
                String,
                self._joint_limit_status_topic,
                self._on_joint_limit_status,
                input_qos,
            )
        )

        self._effort_limit_status_subscription = (
            self.create_subscription(
                String,
                self._effort_limit_status_topic,
                self._on_effort_limit_status,
                input_qos,
            )
        )

        self._thermal_status_subscription = (
            self.create_subscription(
                String,
                self._thermal_status_topic,
                self._on_thermal_status,
                input_qos,
            )
        )

        self._estop_status_subscription = (
            self.create_subscription(
                String,
                self._estop_status_topic,
                self._on_estop_status,
                input_qos,
            )
        )

        self._shutdown_inhibit_status_subscription = (
            self.create_subscription(
                String,
                self._shutdown_inhibit_status_topic,
                self._on_shutdown_inhibit_status,
                input_qos,
            )
        )

        self._candidate_command_subscription = (
            self.create_subscription(
                JointImpedanceCommand,
                self._candidate_command_topic,
                self._on_candidate_command,
                input_qos,
            )
        )

        self._final_command_publisher = (
            self.create_publisher(
                JointImpedanceCommand,
                self._final_command_topic,
                output_qos,
            )
        )

        self._status_publisher = (
            self.create_publisher(
                String,
                self._status_topic,
                status_qos,
            )
        )

        self._diagnostics_publisher = (
            self.create_publisher(
                DiagnosticArray,
                self._diagnostics_topic,
                input_qos,
            )
        )

        self._authorization_service = (
            self.create_service(
                SetBool,
                self._authorization_service_name,
                self._on_set_authorization,
            )
        )

        self._force_authorization_service = (
            self.create_service(
                SetBool,
                self._force_authorization_service_name,
                self._on_set_force_authorization,
            )
        )

        self._fault_reset_service = (
            self.create_service(
                Trigger,
                self._fault_reset_service_name,
                self._on_reset_faults,
            )
        )

        self._evaluation_timer = (
            self.create_timer(
                1.0 / self._publish_rate_hz,
                self._evaluate_publish_and_output,
                clock=self._steady_clock,
            )
        )

    def _steady_now_sec(self) -> float:
        return (
            self._steady_clock.now().nanoseconds
            * 1.0e-9
        )

    def _record_state_input(
        self,
        input_name: str,
        message: Any,
    ) -> None:
        slot = self._state_inputs[
            input_name
        ]

        slot.message = message
        slot.message_count += 1
        slot.receive_time_sec = (
            self._steady_now_sec()
        )

    def _on_candidate_command(
        self,
        message: JointImpedanceCommand,
    ) -> None:
        self._candidate_command.message = message
        self._candidate_command.message_count += 1
        self._candidate_command.receive_time_sec = (
            self._steady_now_sec()
        )

    def _on_joint_limit_status(
        self,
        message: String,
    ) -> None:
        self._joint_limit_status.message_count += 1

        self._joint_limit_status.receive_time_sec = (
            self._steady_now_sec()
        )

        self._joint_limit_status_parse_error = ""

        try:
            payload = json.loads(
                message.data
            )
        except (
            json.JSONDecodeError,
            TypeError,
        ) as error:
            self._joint_limit_status.message = None

            self._joint_limit_status_parse_error = (
                "JSON_DECODE_ERROR"
                f"({type(error).__name__})"
            )
            return

        if not isinstance(
            payload,
            dict,
        ):
            self._joint_limit_status.message = None

            self._joint_limit_status_parse_error = (
                "STATUS_PAYLOAD_NOT_OBJECT"
            )
            return

        self._joint_limit_status.message = (
            payload
        )

    def _on_effort_limit_status(
        self,
        message: String,
    ) -> None:
        self._effort_limit_status.message_count += 1

        self._effort_limit_status.receive_time_sec = (
            self._steady_now_sec()
        )

        self._effort_limit_status_parse_error = ""

        try:
            payload = json.loads(
                message.data
            )
        except (
            json.JSONDecodeError,
            TypeError,
        ) as error:
            self._effort_limit_status.message = None

            self._effort_limit_status_parse_error = (
                "JSON_DECODE_ERROR"
                f"({type(error).__name__})"
            )
            return

        if not isinstance(
            payload,
            dict,
        ):
            self._effort_limit_status.message = None

            self._effort_limit_status_parse_error = (
                "STATUS_PAYLOAD_NOT_OBJECT"
            )
            return

        self._effort_limit_status.message = (
            payload
        )

    def _on_thermal_status(
        self,
        message: String,
    ) -> None:
        self._thermal_status.message_count += 1

        self._thermal_status.receive_time_sec = (
            self._steady_now_sec()
        )

        self._thermal_status_parse_error = ""

        try:
            payload = json.loads(
                message.data
            )

        except (
            json.JSONDecodeError,
            TypeError,
        ) as error:
            self._thermal_status.message = None

            self._thermal_status_parse_error = (
                "JSON_DECODE_ERROR"
                f"({type(error).__name__})"
            )

            return

        if not isinstance(
            payload,
            dict,
        ):
            self._thermal_status.message = None

            self._thermal_status_parse_error = (
                "STATUS_PAYLOAD_NOT_OBJECT"
            )

            return

        self._thermal_status.message = payload

    def _on_estop_status(
        self,
        message: String,
    ) -> None:
        self._estop_status.message_count += 1

        self._estop_status.receive_time_sec = (
            self._steady_now_sec()
        )

        self._estop_status_parse_error = ""

        try:
            payload = json.loads(
                message.data
            )

        except (
            json.JSONDecodeError,
            TypeError,
        ) as error:
            self._estop_status.message = None

            self._estop_status_parse_error = (
                "JSON_DECODE_ERROR"
                f"({type(error).__name__})"
            )

            return

        if not isinstance(
            payload,
            dict,
        ):
            self._estop_status.message = None

            self._estop_status_parse_error = (
                "STATUS_PAYLOAD_NOT_OBJECT"
            )

            return

        self._estop_status.message = payload

    def _on_shutdown_inhibit_status(
        self,
        message: String,
    ) -> None:
        self._shutdown_inhibit_status.message_count += 1

        self._shutdown_inhibit_status.receive_time_sec = (
            self._steady_now_sec()
        )

        self._shutdown_inhibit_status_parse_error = ""

        try:
            payload = json.loads(
                message.data
            )

        except (
            json.JSONDecodeError,
            TypeError,
        ) as error:
            self._shutdown_inhibit_status.message = None

            self._shutdown_inhibit_status_parse_error = (
                "JSON_DECODE_ERROR"
                f"({type(error).__name__})"
            )

            return

        if not isinstance(
            payload,
            dict,
        ):
            self._shutdown_inhibit_status.message = None

            self._shutdown_inhibit_status_parse_error = (
                "STATUS_PAYLOAD_NOT_OBJECT"
            )

            return

        self._shutdown_inhibit_status.message = payload

    def _evaluate_joint_limit_status(
        self,
        now_sec: float,
    ) -> GateResult:
        slot = self._joint_limit_status

        reasons: list[str] = []

        age_sec = self._slot_age(
            slot,
            now_sec,
        )

        if slot.receive_time_sec is None:
            return GateResult(
                False,
                ["NO_MESSAGE"],
            )

        if age_sec is None:
            return GateResult(
                False,
                ["NO_RECEIVE_TIME"],
            )

        if age_sec > slot.timeout_sec:
            return GateResult(
                False,
                [
                    (
                        "RECEIVE_TIMEOUT"
                        f"({age_sec:.3f}>"
                        f"{slot.timeout_sec:.3f})"
                    )
                ],
            )

        if self._joint_limit_status_parse_error:
            return GateResult(
                False,
                [
                    self._joint_limit_status_parse_error
                ],
            )

        payload = slot.message

        if not isinstance(
            payload,
            dict,
        ):
            return GateResult(
                False,
                ["NO_VALID_PAYLOAD"],
            )

        schema_version = payload.get(
            "schema_version"
        )

        if schema_version != 1:
            reasons.append(
                "SCHEMA_VERSION_INVALID"
                f"({schema_version!r})"
            )

        limit_status = payload.get(
            "limit_status"
        )

        if (
            isinstance(limit_status, bool)
            or not isinstance(
                limit_status,
                int,
            )
        ):
            reasons.append(
                "LIMIT_STATUS_NOT_INTEGER"
            )

        contract_valid = (
            payload.get(
                "contract_valid"
            )
            is True
        )

        state_received = (
            payload.get(
                "state_received"
            )
            is True
        )

        joint_state_valid = (
            payload.get(
                "joint_state_valid"
            )
            is True
        )

        state_synchronized = (
            payload.get(
                "state_synchronized"
            )
            is True
        )

        if not contract_valid:
            reasons.append(
                "CONTRACT_INVALID"
            )

        if not state_received:
            reasons.append(
                "SOURCE_STATE_NOT_RECEIVED"
            )

        if not joint_state_valid:
            reasons.append(
                "SOURCE_JOINT_STATE_INVALID"
            )

        if not state_synchronized:
            reasons.append(
                "SOURCE_STATE_UNSYNCHRONIZED"
            )

        warning_joint_count = payload.get(
            "warning_joint_count",
            0,
        )

        violation_joint_count = payload.get(
            "violation_joint_count",
            0,
        )

        warning_count_valid = (
            not isinstance(
                warning_joint_count,
                bool,
            )
            and isinstance(
                warning_joint_count,
                int,
            )
            and warning_joint_count >= 0
        )

        violation_count_valid = (
            not isinstance(
                violation_joint_count,
                bool,
            )
            and isinstance(
                violation_joint_count,
                int,
            )
            and violation_joint_count >= 0
        )

        if not warning_count_valid:
            reasons.append(
                "WARNING_COUNT_INVALID"
            )

        if not violation_count_valid:
            reasons.append(
                "VIOLATION_COUNT_INVALID"
            )

        if reasons:
            return GateResult(
                False,
                reasons,
            )

        if (
            limit_status
            == JOINT_LIMIT_STATUS_OK
        ):
            if warning_joint_count != 0:
                reasons.append(
                    "OK_WITH_NONZERO_WARNING_COUNT"
                )

            if violation_joint_count != 0:
                reasons.append(
                    "OK_WITH_NONZERO_VIOLATION_COUNT"
                )

            return GateResult(
                len(reasons) == 0,
                reasons,
            )

        if (
            limit_status
            == JOINT_LIMIT_STATUS_UNKNOWN
        ):
            reasons.append(
                "LIMIT_STATUS_UNKNOWN"
            )

        elif (
            limit_status
            == JOINT_LIMIT_STATUS_WARNING
        ):
            reasons.append(
                "LIMIT_STATUS_WARNING"
                f"({warning_joint_count})"
            )

        elif (
            limit_status
            == JOINT_LIMIT_STATUS_VIOLATION
        ):
            reasons.append(
                "LIMIT_STATUS_VIOLATION"
                f"({violation_joint_count})"
            )

        elif (
            limit_status
            == JOINT_LIMIT_STATUS_INVALID
        ):
            reasons.append(
                "LIMIT_STATUS_INVALID"
            )

        else:
            reasons.append(
                "LIMIT_STATUS_UNSUPPORTED"
                f"({limit_status})"
            )

        return GateResult(
            False,
            reasons,
        )

    def _evaluate_effort_limit_status(
        self,
        now_sec: float,
    ) -> GateResult:
        slot = self._effort_limit_status

        reasons: list[str] = []

        age_sec = self._slot_age(
            slot,
            now_sec,
        )

        if slot.receive_time_sec is None:
            return GateResult(
                False,
                ["NO_MESSAGE"],
            )

        if age_sec is None:
            return GateResult(
                False,
                ["NO_RECEIVE_TIME"],
            )

        if age_sec > slot.timeout_sec:
            return GateResult(
                False,
                [
                    (
                        "RECEIVE_TIMEOUT"
                        f"({age_sec:.3f}>"
                        f"{slot.timeout_sec:.3f})"
                    )
                ],
            )

        if self._effort_limit_status_parse_error:
            return GateResult(
                False,
                [
                    self._effort_limit_status_parse_error
                ],
            )

        payload = slot.message

        if not isinstance(
            payload,
            dict,
        ):
            return GateResult(
                False,
                ["NO_VALID_PAYLOAD"],
            )

        schema_version = payload.get(
            "schema_version"
        )

        if schema_version != 1:
            reasons.append(
                "SCHEMA_VERSION_INVALID"
                f"({schema_version!r})"
            )

        limit_status = payload.get(
            "limit_status"
        )

        if (
            isinstance(limit_status, bool)
            or not isinstance(
                limit_status,
                int,
            )
        ):
            reasons.append(
                "LIMIT_STATUS_NOT_INTEGER"
            )

        if (
            payload.get(
                "contract_valid"
            )
            is not True
        ):
            reasons.append(
                "CONTRACT_INVALID"
            )

        if (
            payload.get(
                "state_received"
            )
            is not True
        ):
            reasons.append(
                "SOURCE_STATE_NOT_RECEIVED"
            )

        if (
            payload.get(
                "joint_state_valid"
            )
            is not True
        ):
            reasons.append(
                "SOURCE_JOINT_STATE_INVALID"
            )

        if (
            payload.get(
                "effort_valid"
            )
            is not True
        ):
            reasons.append(
                "SOURCE_EFFORT_INVALID"
            )

        if (
            payload.get(
                "state_synchronized"
            )
            is not True
        ):
            reasons.append(
                "SOURCE_STATE_UNSYNCHRONIZED"
            )

        warning_joint_count = payload.get(
            "warning_joint_count",
            0,
        )

        violation_joint_count = payload.get(
            "violation_joint_count",
            0,
        )

        warning_count_valid = (
            not isinstance(
                warning_joint_count,
                bool,
            )
            and isinstance(
                warning_joint_count,
                int,
            )
            and warning_joint_count >= 0
        )

        violation_count_valid = (
            not isinstance(
                violation_joint_count,
                bool,
            )
            and isinstance(
                violation_joint_count,
                int,
            )
            and violation_joint_count >= 0
        )

        if not warning_count_valid:
            reasons.append(
                "WARNING_COUNT_INVALID"
            )

        if not violation_count_valid:
            reasons.append(
                "VIOLATION_COUNT_INVALID"
            )

        if reasons:
            return GateResult(
                False,
                reasons,
            )

        if (
            limit_status
            == EFFORT_LIMIT_STATUS_OK
        ):
            if (
                payload.get(
                    "hardware_specification_complete"
                )
                is not True
            ):
                reasons.append(
                    "HARDWARE_SPECIFICATION_INCOMPLETE"
                )

            if (
                payload.get(
                    "hardware_torque_limits_validated"
                )
                is not True
            ):
                reasons.append(
                    "HARDWARE_TORQUE_LIMITS_UNVALIDATED"
                )

            if self._safety_profile == "simulation":
                if (
                    payload.get(
                        "safety_profile"
                    )
                    != "simulation"
                ):
                    reasons.append(
                        "EFFORT_PROFILE_NOT_SIMULATION"
                    )

                if (
                    payload.get(
                        "simulation_backend_semantics_approved"
                    )
                    is not True
                ):
                    reasons.append(
                        "EFFORT_SIMULATION_BACKEND_"
                        "SEMANTICS_UNAPPROVED"
                    )

                if (
                    payload.get(
                        "simulation_enforcement_enabled"
                    )
                    is not True
                ):
                    reasons.append(
                        "EFFORT_SIMULATION_"
                        "ENFORCEMENT_DISABLED"
                    )

                if (
                    payload.get(
                        "simulation_qualification_complete"
                    )
                    is not True
                ):
                    reasons.append(
                        "EFFORT_SIMULATION_"
                        "QUALIFICATION_INCOMPLETE"
                    )

                if (
                    payload.get(
                        "production_enforcement_enabled"
                    )
                    is not False
                ):
                    reasons.append(
                        "EFFORT_SIMULATION_FALSELY_"
                        "PRODUCTION_QUALIFIED"
                    )

            else:
                if (
                    payload.get(
                        "backend_semantics_approved"
                    )
                    is not True
                ):
                    reasons.append(
                        "BACKEND_SEMANTICS_UNAPPROVED"
                    )

                if (
                    payload.get(
                        "production_enforcement_enabled"
                    )
                    is not True
                ):
                    reasons.append(
                        "PRODUCTION_ENFORCEMENT_DISABLED"
                    )

            if warning_joint_count != 0:
                reasons.append(
                    "OK_WITH_NONZERO_WARNING_COUNT"
                )

            if violation_joint_count != 0:
                reasons.append(
                    "OK_WITH_NONZERO_VIOLATION_COUNT"
                )

            return GateResult(
                len(reasons) == 0,
                reasons,
            )

        if (
            limit_status
            == EFFORT_LIMIT_STATUS_UNKNOWN
        ):
            reasons.append(
                "LIMIT_STATUS_UNKNOWN"
            )

        elif (
            limit_status
            == EFFORT_LIMIT_STATUS_WARNING
        ):
            reasons.append(
                "LIMIT_STATUS_WARNING"
                f"({warning_joint_count})"
            )

        elif (
            limit_status
            == EFFORT_LIMIT_STATUS_VIOLATION
        ):
            reasons.append(
                "LIMIT_STATUS_VIOLATION"
                f"({violation_joint_count})"
            )

        elif (
            limit_status
            == EFFORT_LIMIT_STATUS_INVALID
        ):
            reasons.append(
                "LIMIT_STATUS_INVALID"
            )

        else:
            reasons.append(
                "LIMIT_STATUS_UNSUPPORTED"
                f"({limit_status})"
            )

        return GateResult(
            False,
            reasons,
        )


    def _evaluate_thermal_status(
        self,
        now_sec: float,
    ) -> GateResult:
        slot = self._thermal_status

        reasons: list[str] = []

        age_sec = self._slot_age(
            slot,
            now_sec,
        )

        if slot.receive_time_sec is None:
            return GateResult(
                False,
                ["NO_MESSAGE"],
            )

        if age_sec is None:
            return GateResult(
                False,
                ["NO_RECEIVE_TIME"],
            )

        if age_sec > slot.timeout_sec:
            return GateResult(
                False,
                [
                    (
                        "RECEIVE_TIMEOUT"
                        f"({age_sec:.3f}>"
                        f"{slot.timeout_sec:.3f})"
                    )
                ],
            )

        if self._thermal_status_parse_error:
            return GateResult(
                False,
                [
                    self._thermal_status_parse_error
                ],
            )

        payload = slot.message

        if not isinstance(
            payload,
            dict,
        ):
            return GateResult(
                False,
                ["NO_VALID_PAYLOAD"],
            )

        schema_version = payload.get(
            "schema_version"
        )

        if schema_version != 1:
            reasons.append(
                "SCHEMA_VERSION_INVALID"
                f"({schema_version!r})"
            )

        thermal_status = payload.get(
            "thermal_status"
        )

        if (
            isinstance(thermal_status, bool)
            or not isinstance(
                thermal_status,
                int,
            )
        ):
            reasons.append(
                "THERMAL_STATUS_NOT_INTEGER"
            )

        if (
            payload.get(
                "contract_valid"
            )
            is not True
        ):
            reasons.append(
                "CONTRACT_INVALID"
            )

        warning_source_count = payload.get(
            "warning_source_count",
            0,
        )

        critical_source_count = payload.get(
            "critical_source_count",
            0,
        )

        invalid_source_count = payload.get(
            "invalid_source_count",
            0,
        )

        warning_count_valid = (
            not isinstance(
                warning_source_count,
                bool,
            )
            and isinstance(
                warning_source_count,
                int,
            )
            and warning_source_count >= 0
        )

        critical_count_valid = (
            not isinstance(
                critical_source_count,
                bool,
            )
            and isinstance(
                critical_source_count,
                int,
            )
            and critical_source_count >= 0
        )

        invalid_count_valid = (
            not isinstance(
                invalid_source_count,
                bool,
            )
            and isinstance(
                invalid_source_count,
                int,
            )
            and invalid_source_count >= 0
        )

        if not warning_count_valid:
            reasons.append(
                "WARNING_SOURCE_COUNT_INVALID"
            )

        if not critical_count_valid:
            reasons.append(
                "CRITICAL_SOURCE_COUNT_INVALID"
            )

        if not invalid_count_valid:
            reasons.append(
                "INVALID_SOURCE_COUNT_INVALID"
            )

        if reasons:
            return GateResult(
                False,
                reasons,
            )

        if (
            thermal_status
            == THERMAL_STATUS_OK
        ):
            if (
                payload.get(
                    "input_received"
                )
                is not True
            ):
                reasons.append(
                    "THERMAL_INPUT_NOT_RECEIVED"
                )

            if (
                payload.get(
                    "actuator_temperature_semantics_approved"
                )
                is not True
            ):
                reasons.append(
                    "ACTUATOR_TEMPERATURE_SEMANTICS_UNAPPROVED"
                )

            if (
                payload.get(
                    "actuator_limits_validated"
                )
                is not True
            ):
                reasons.append(
                    "ACTUATOR_LIMITS_UNVALIDATED"
                )

            if (
                payload.get(
                    "compute_temperature_semantics_approved"
                )
                is not True
            ):
                reasons.append(
                    "COMPUTE_TEMPERATURE_SEMANTICS_UNAPPROVED"
                )

            if (
                payload.get(
                    "compute_limits_validated"
                )
                is not True
            ):
                reasons.append(
                    "COMPUTE_LIMITS_UNVALIDATED"
                )

            if self._safety_profile == "simulation":
                if (
                    payload.get(
                        "safety_profile"
                    )
                    != "simulation"
                ):
                    reasons.append(
                        "THERMAL_PROFILE_NOT_SIMULATION"
                    )

                if (
                    payload.get(
                        "simulation_enforcement_enabled"
                    )
                    is not True
                ):
                    reasons.append(
                        "SIMULATION_ENFORCEMENT_DISABLED"
                    )

                if (
                    payload.get(
                        "simulation_qualification_complete"
                    )
                    is not True
                ):
                    reasons.append(
                        "THERMAL_SIMULATION_"
                        "QUALIFICATION_INCOMPLETE"
                    )

            else:
                if (
                    payload.get(
                        "production_enforcement_enabled"
                    )
                    is not True
                ):
                    reasons.append(
                        "PRODUCTION_ENFORCEMENT_DISABLED"
                    )

            if warning_source_count != 0:
                reasons.append(
                    "OK_WITH_WARNING_SOURCES"
                )

            if critical_source_count != 0:
                reasons.append(
                    "OK_WITH_CRITICAL_SOURCES"
                )

            if invalid_source_count != 0:
                reasons.append(
                    "OK_WITH_INVALID_SOURCES"
                )

            return GateResult(
                len(reasons) == 0,
                reasons,
            )

        if (
            thermal_status
            == THERMAL_STATUS_UNKNOWN
        ):
            reasons.append(
                "THERMAL_STATUS_UNKNOWN"
            )

        elif (
            thermal_status
            == THERMAL_STATUS_WARNING
        ):
            reasons.append(
                "THERMAL_STATUS_WARNING"
                f"({warning_source_count})"
            )

        elif (
            thermal_status
            == THERMAL_STATUS_CRITICAL
        ):
            reasons.append(
                "THERMAL_STATUS_CRITICAL"
                f"({critical_source_count})"
            )

        elif (
            thermal_status
            == THERMAL_STATUS_INVALID
        ):
            reasons.append(
                "THERMAL_STATUS_INVALID"
            )

        else:
            reasons.append(
                "THERMAL_STATUS_UNSUPPORTED"
                f"({thermal_status})"
            )

        return GateResult(
            False,
            reasons,
        )

    def _evaluate_estop_status(
        self,
        now_sec: float,
    ) -> GateResult:
        slot = self._estop_status

        reasons: list[str] = []

        age_sec = self._slot_age(
            slot,
            now_sec,
        )

        if slot.receive_time_sec is None:
            return GateResult(
                False,
                ["NO_MESSAGE"],
            )

        if age_sec is None:
            return GateResult(
                False,
                ["NO_RECEIVE_TIME"],
            )

        if age_sec > slot.timeout_sec:
            return GateResult(
                False,
                [
                    (
                        "RECEIVE_TIMEOUT"
                        f"({age_sec:.3f}>"
                        f"{slot.timeout_sec:.3f})"
                    )
                ],
            )

        if self._estop_status_parse_error:
            return GateResult(
                False,
                [
                    self._estop_status_parse_error
                ],
            )

        payload = slot.message

        if not isinstance(
            payload,
            dict,
        ):
            return GateResult(
                False,
                ["NO_VALID_PAYLOAD"],
            )

        schema_version = payload.get(
            "schema_version"
        )

        if schema_version != 1:
            reasons.append(
                "SCHEMA_VERSION_INVALID"
                f"({schema_version!r})"
            )

        estop_status = payload.get(
            "estop_status"
        )

        if (
            isinstance(estop_status, bool)
            or not isinstance(
                estop_status,
                int,
            )
        ):
            reasons.append(
                "ESTOP_STATUS_NOT_INTEGER"
            )

        if (
            payload.get(
                "contract_valid"
            )
            is not True
        ):
            reasons.append(
                "CONTRACT_INVALID"
            )

        if (
            payload.get(
                "authorization_policy"
            )
            != "ONLY_ESTOP_CLEAR_PASSES"
        ):
            reasons.append(
                "ESTOP_POLICY_INVALID"
            )

        if (
            payload.get(
                "passive_observer"
            )
            is not True
        ):
            reasons.append(
                "ESTOP_SUPERVISOR_NOT_PASSIVE"
            )

        forbidden_authority_fields = (
            "physical_estop_reset_requested",
            "contactor_close_requested",
            "actuator_power_enable_requested",
            "automatic_rearm_requested",
            "controller_activation_requested",
            "command_output_created",
        )

        for field in forbidden_authority_fields:
            if payload.get(field) is not False:
                reasons.append(
                    "FORBIDDEN_ESTOP_AUTHORITY:"
                    f"{field}"
                )

        if reasons:
            return GateResult(
                False,
                reasons,
            )

        # Effective CLEAR is the only passing E-stop state.
        if estop_status == ESTOP_STATUS_CLEAR:
            if (
                payload.get(
                    "input_received"
                )
                is not True
            ):
                reasons.append(
                    "ESTOP_INPUT_NOT_RECEIVED"
                )

            if (
                payload.get(
                    "observed_estop_status"
                )
                != ESTOP_STATUS_CLEAR
            ):
                reasons.append(
                    "OBSERVED_ESTOP_NOT_CLEAR"
                )

            if self._safety_profile == "simulation":
                if (
                    payload.get(
                        "safety_profile"
                    )
                    != "simulation"
                ):
                    reasons.append(
                        "ESTOP_PROFILE_NOT_SIMULATION"
                    )

                if (
                    payload.get(
                        "source_class"
                    )
                    != "TEST"
                ):
                    reasons.append(
                        "ESTOP_SIMULATION_SOURCE_NOT_TEST"
                    )

                if (
                    payload.get(
                        "simulation_qualification_complete"
                    )
                    is not True
                ):
                    reasons.append(
                        "ESTOP_SIMULATION_"
                        "QUALIFICATION_INCOMPLETE"
                    )

                if (
                    payload.get(
                        "production_qualification_complete"
                    )
                    is not False
                ):
                    reasons.append(
                        "ESTOP_SIMULATION_FALSELY_"
                        "PRODUCTION_QUALIFIED"
                    )

            else:
                if (
                    payload.get(
                        "source_class"
                    )
                    != "PRODUCTION"
                ):
                    reasons.append(
                        "ESTOP_SOURCE_NOT_PRODUCTION"
                    )

                if (
                    payload.get(
                        "production_qualification_complete"
                    )
                    is not True
                ):
                    reasons.append(
                        "ESTOP_PRODUCTION_"
                        "QUALIFICATION_INCOMPLETE"
                    )

            if (
                payload.get(
                    "passes_estop_gate"
                )
                is not True
            ):
                reasons.append(
                    "SUPERVISOR_ESTOP_GATE_NOT_PASSED"
                )

            invalid_reasons = payload.get(
                "invalid_reasons"
            )

            if not isinstance(
                invalid_reasons,
                list,
            ):
                reasons.append(
                    "INVALID_REASONS_NOT_LIST"
                )
            elif invalid_reasons:
                reasons.append(
                    "CLEAR_WITH_INVALID_REASONS"
                )

            hardware_fault_reasons = (
                payload.get(
                    "hardware_fault_reasons"
                )
            )

            if not isinstance(
                hardware_fault_reasons,
                list,
            ):
                reasons.append(
                    "HARDWARE_FAULT_REASONS_NOT_LIST"
                )
            elif hardware_fault_reasons:
                reasons.append(
                    "CLEAR_WITH_HARDWARE_FAULT_REASONS"
                )

            qualification_reasons = (
                payload.get(
                    "qualification_reasons"
                )
            )

            if not isinstance(
                qualification_reasons,
                list,
            ):
                reasons.append(
                    "QUALIFICATION_REASONS_NOT_LIST"
                )
            elif qualification_reasons:
                reasons.append(
                    "CLEAR_WITH_QUALIFICATION_REASONS"
                )

            return GateResult(
                len(reasons) == 0,
                reasons,
            )

        # A non-CLEAR state must never advertise a passing E-stop gate.
        if (
            payload.get(
                "passes_estop_gate"
            )
            is True
        ):
            reasons.append(
                "NONCLEAR_STATUS_WITH_PASS_TRUE"
            )

        if (
            estop_status
            == ESTOP_STATUS_UNKNOWN
        ):
            reasons.append(
                "ESTOP_STATUS_UNKNOWN"
            )

        elif (
            estop_status
            == ESTOP_STATUS_ACTIVE
        ):
            reasons.append(
                "ESTOP_STATUS_ACTIVE"
            )

        elif (
            estop_status
            == ESTOP_STATUS_RESET_REQUIRED
        ):
            reasons.append(
                "ESTOP_STATUS_RESET_REQUIRED"
            )

        elif (
            estop_status
            == ESTOP_STATUS_HARDWARE_FAULT
        ):
            reasons.append(
                "ESTOP_STATUS_HARDWARE_FAULT"
            )

        elif (
            estop_status
            == ESTOP_STATUS_INVALID
        ):
            reasons.append(
                "ESTOP_STATUS_INVALID"
            )

        else:
            reasons.append(
                "ESTOP_STATUS_UNSUPPORTED"
                f"({estop_status})"
            )

        return GateResult(
            False,
            reasons,
        )

    def _evaluate_shutdown_inhibit_status(
        self,
        now_sec: float,
    ) -> GateResult:
        slot = self._shutdown_inhibit_status

        age_sec = self._slot_age(
            slot,
            now_sec,
        )

        if slot.receive_time_sec is None:
            return GateResult(
                False,
                ["NO_MESSAGE"],
            )

        if age_sec is None:
            return GateResult(
                False,
                ["NO_RECEIVE_TIME"],
            )

        if age_sec > slot.timeout_sec:
            return GateResult(
                False,
                [
                    (
                        "RECEIVE_TIMEOUT"
                        f"({age_sec:.3f}>"
                        f"{slot.timeout_sec:.3f})"
                    )
                ],
            )

        if self._shutdown_inhibit_status_parse_error:
            return GateResult(
                False,
                [
                    self._shutdown_inhibit_status_parse_error
                ],
            )

        payload = slot.message

        if not isinstance(
            payload,
            dict,
        ):
            return GateResult(
                False,
                ["NO_VALID_PAYLOAD"],
            )

        reasons: list[str] = []

        schema_version = payload.get(
            "schema_version"
        )

        if schema_version != 1:
            reasons.append(
                "SCHEMA_VERSION_INVALID"
                f"({schema_version!r})"
            )

        state = payload.get(
            "state"
        )

        request_received = payload.get(
            "request_received"
        )

        shutdown_motion_inhibit = payload.get(
            "shutdown_motion_inhibit"
        )

        motion_allowed = payload.get(
            "motion_allowed"
        )

        if not isinstance(
            request_received,
            bool,
        ):
            reasons.append(
                "REQUEST_RECEIVED_NOT_BOOL"
            )

        if not isinstance(
            shutdown_motion_inhibit,
            bool,
        ):
            reasons.append(
                "SHUTDOWN_INHIBIT_NOT_BOOL"
            )

        if not isinstance(
            motion_allowed,
            bool,
        ):
            reasons.append(
                "MOTION_ALLOWED_NOT_BOOL"
            )

        if reasons:
            return GateResult(
                False,
                reasons,
            )

        if state == "CLEAR":

            if request_received is not True:
                reasons.append(
                    "SHUTDOWN_INPUT_NOT_RECEIVED"
                )

            if shutdown_motion_inhibit is not False:
                reasons.append(
                    "CLEAR_WITH_INHIBIT_TRUE"
                )

            if motion_allowed is not True:
                reasons.append(
                    "CLEAR_WITH_MOTION_NOT_ALLOWED"
                )

            return GateResult(
                len(reasons) == 0,
                reasons,
            )

        if state == "INHIBITED":

            if shutdown_motion_inhibit is not True:
                reasons.append(
                    "INHIBITED_WITH_INHIBIT_FALSE"
                )

            if motion_allowed is not False:
                reasons.append(
                    "INHIBITED_WITH_MOTION_ALLOWED"
                )

            reasons.append(
                "SHUTDOWN_INHIBITED"
            )

            return GateResult(
                False,
                reasons,
            )

        if state == "UNKNOWN":

            reasons.append(
                "SHUTDOWN_INHIBIT_UNKNOWN"
            )

            return GateResult(
                False,
                reasons,
            )

        reasons.append(
            "SHUTDOWN_INHIBIT_STATE_UNSUPPORTED"
            f"({state!r})"
        )

        return GateResult(
            False,
            reasons,
        )

    def _joint_limit_status_summary(
        self,
        now_sec: float,
    ) -> dict[str, Any]:
        slot = self._joint_limit_status

        payload = (
            slot.message
            if isinstance(
                slot.message,
                dict,
            )
            else {}
        )

        return {
            "topic":
                self._joint_limit_status_topic,
            "policy":
                "ONLY_OK_PASSES",
            "timeout_sec":
                slot.timeout_sec,
            "message_count":
                slot.message_count,
            "receive_age_sec":
                self._slot_age(
                    slot,
                    now_sec,
                ),
            "parse_error":
                self._joint_limit_status_parse_error,
            "schema_version":
                payload.get(
                    "schema_version"
                ),
            "limit_status":
                payload.get(
                    "limit_status"
                ),
            "limit_status_name":
                payload.get(
                    "limit_status_name"
                ),
            "contract_valid":
                payload.get(
                    "contract_valid"
                ),
            "state_received":
                payload.get(
                    "state_received"
                ),
            "joint_state_valid":
                payload.get(
                    "joint_state_valid"
                ),
            "state_synchronized":
                payload.get(
                    "state_synchronized"
                ),
            "warning_joint_count":
                payload.get(
                    "warning_joint_count"
                ),
            "violation_joint_count":
                payload.get(
                    "violation_joint_count"
                ),
        }

    def _effort_limit_status_summary(
        self,
        now_sec: float,
    ) -> dict[str, Any]:
        slot = self._effort_limit_status

        payload = (
            slot.message
            if isinstance(
                slot.message,
                dict,
            )
            else {}
        )

        return {
            "topic":
                self._effort_limit_status_topic,
            "policy":
                "ONLY_OK_PASSES",
            "timeout_sec":
                slot.timeout_sec,
            "message_count":
                slot.message_count,
            "receive_age_sec":
                self._slot_age(
                    slot,
                    now_sec,
                ),
            "parse_error":
                self._effort_limit_status_parse_error,
            "schema_version":
                payload.get(
                    "schema_version"
                ),
            "limit_status":
                payload.get(
                    "limit_status"
                ),
            "limit_status_name":
                payload.get(
                    "limit_status_name"
                ),
            "observed_limit_status":
                payload.get(
                    "observed_limit_status"
                ),
            "observed_limit_status_name":
                payload.get(
                    "observed_limit_status_name"
                ),
            "contract_valid":
                payload.get(
                    "contract_valid"
                ),
            "state_received":
                payload.get(
                    "state_received"
                ),
            "joint_state_valid":
                payload.get(
                    "joint_state_valid"
                ),
            "effort_valid":
                payload.get(
                    "effort_valid"
                ),
            "state_synchronized":
                payload.get(
                    "state_synchronized"
                ),
            "warning_joint_count":
                payload.get(
                    "warning_joint_count"
                ),
            "violation_joint_count":
                payload.get(
                    "violation_joint_count"
                ),
            "hardware_specification_complete":
                payload.get(
                    "hardware_specification_complete"
                ),
            "hardware_torque_limits_validated":
                payload.get(
                    "hardware_torque_limits_validated"
                ),
            "backend_semantics_approved":
                payload.get(
                    "backend_semantics_approved"
                ),
            "peak_duration_validated":
                payload.get(
                    "peak_duration_validated"
                ),
            "production_enforcement_enabled":
                payload.get(
                    "production_enforcement_enabled"
                ),
            "qualification_reasons":
                payload.get(
                    "qualification_reasons"
                ),
            "safety_profile":
                payload.get(
                    "safety_profile"
                ),

            "simulation_backend_semantics_approved":
                payload.get(
                    "simulation_backend_semantics_approved"
                ),

            "simulation_enforcement_enabled":
                payload.get(
                    "simulation_enforcement_enabled"
                ),

            "simulation_qualification_complete":
                payload.get(
                    "simulation_qualification_complete"
                ),
        }


    def _thermal_status_summary(
        self,
        now_sec: float,
    ) -> dict[str, Any]:
        slot = self._thermal_status

        payload = (
            slot.message
            if isinstance(
                slot.message,
                dict,
            )
            else {}
        )

        return {
            "topic":
                self._thermal_status_topic,
            "policy":
                "ONLY_OK_PASSES",
            "safety_profile":
                payload.get(
                    "safety_profile"
                ),
            "timeout_sec":
                slot.timeout_sec,
            "message_count":
                slot.message_count,
            "receive_age_sec":
                self._slot_age(
                    slot,
                    now_sec,
                ),
            "parse_error":
                self._thermal_status_parse_error,
            "schema_version":
                payload.get(
                    "schema_version"
                ),
            "thermal_status":
                payload.get(
                    "thermal_status"
                ),
            "thermal_status_name":
                payload.get(
                    "thermal_status_name"
                ),
            "observed_thermal_status":
                payload.get(
                    "observed_thermal_status"
                ),
            "observed_thermal_status_name":
                payload.get(
                    "observed_thermal_status_name"
                ),
            "contract_valid":
                payload.get(
                    "contract_valid"
                ),
            "input_received":
                payload.get(
                    "input_received"
                ),
            "warning_source_count":
                payload.get(
                    "warning_source_count"
                ),
            "critical_source_count":
                payload.get(
                    "critical_source_count"
                ),
            "invalid_source_count":
                payload.get(
                    "invalid_source_count"
                ),
            "warning_sources":
                payload.get(
                    "warning_sources"
                ),
            "critical_sources":
                payload.get(
                    "critical_sources"
                ),
            "invalid_sources":
                payload.get(
                    "invalid_sources"
                ),
            "actuator_temperature_semantics_approved":
                payload.get(
                    "actuator_temperature_semantics_approved"
                ),
            "actuator_limits_validated":
                payload.get(
                    "actuator_limits_validated"
                ),
            "compute_temperature_semantics_approved":
                payload.get(
                    "compute_temperature_semantics_approved"
                ),
            "compute_limits_validated":
                payload.get(
                    "compute_limits_validated"
                ),
            "production_enforcement_enabled":
                payload.get(
                    "production_enforcement_enabled"
                ),
            "simulation_enforcement_enabled":
                payload.get(
                    "simulation_enforcement_enabled"
                ),
            "simulation_qualification_complete":
                payload.get(
                    "simulation_qualification_complete"
                ),
            "qualification_reasons":
                payload.get(
                    "qualification_reasons"
                ),
        }

    def _estop_status_summary(
        self,
        now_sec: float,
    ) -> dict[str, Any]:
        slot = self._estop_status

        payload = (
            slot.message
            if isinstance(
                slot.message,
                dict,
            )
            else {}
        )

        return {
            "topic":
                self._estop_status_topic,
            "policy":
                "ONLY_ESTOP_CLEAR_PASSES",
            "safety_profile":
                payload.get(
                    "safety_profile"
                ),
            "timeout_sec":
                slot.timeout_sec,
            "message_count":
                slot.message_count,
            "receive_age_sec":
                self._slot_age(
                    slot,
                    now_sec,
                ),
            "parse_error":
                self._estop_status_parse_error,
            "schema_version":
                payload.get(
                    "schema_version"
                ),
            "authorization_policy":
                payload.get(
                    "authorization_policy"
                ),
            "estop_status":
                payload.get(
                    "estop_status"
                ),
            "estop_status_name":
                payload.get(
                    "estop_status_name"
                ),
            "observed_estop_status":
                payload.get(
                    "observed_estop_status"
                ),
            "observed_estop_status_name":
                payload.get(
                    "observed_estop_status_name"
                ),
            "contract_valid":
                payload.get(
                    "contract_valid"
                ),
            "input_received":
                payload.get(
                    "input_received"
                ),
            "input_age_sec":
                payload.get(
                    "input_age_sec"
                ),
            "source":
                payload.get(
                    "source"
                ),
            "source_class":
                payload.get(
                    "source_class"
                ),
            "source_sequence":
                payload.get(
                    "source_sequence"
                ),
            "passes_estop_gate":
                payload.get(
                    "passes_estop_gate"
                ),
            "production_qualification_complete":
                payload.get(
                    "production_qualification_complete"
                ),
            "simulation_qualification_complete":
                payload.get(
                    "simulation_qualification_complete"
                ),
            "invalid_reasons":
                payload.get(
                    "invalid_reasons"
                ),
            "hardware_fault_reasons":
                payload.get(
                    "hardware_fault_reasons"
                ),
            "qualification_reasons":
                payload.get(
                    "qualification_reasons"
                ),
            "passive_observer":
                payload.get(
                    "passive_observer"
                ),
            "physical_estop_reset_requested":
                payload.get(
                    "physical_estop_reset_requested"
                ),
            "contactor_close_requested":
                payload.get(
                    "contactor_close_requested"
                ),
            "actuator_power_enable_requested":
                payload.get(
                    "actuator_power_enable_requested"
                ),
            "automatic_rearm_requested":
                payload.get(
                    "automatic_rearm_requested"
                ),
            "controller_activation_requested":
                payload.get(
                    "controller_activation_requested"
                ),
            "command_output_created":
                payload.get(
                    "command_output_created"
                ),
        }

    @staticmethod
    def _slot_age(
        slot: InputSlot,
        now_sec: float,
    ) -> Optional[float]:
        if slot.receive_time_sec is None:
            return None

        return max(
            0.0,
            now_sec - slot.receive_time_sec,
        )

    def _evaluate_watchdog(
        self,
        slot: InputSlot,
        now_sec: float,
    ) -> GateResult:
        if slot.message is None:
            return GateResult(
                False,
                ["NO_MESSAGE"],
            )

        age_sec = self._slot_age(
            slot,
            now_sec,
        )

        if age_sec is None:
            return GateResult(
                False,
                ["NO_RECEIVE_TIME"],
            )

        if age_sec > slot.timeout_sec:
            return GateResult(
                False,
                [
                    (
                        "RECEIVE_TIMEOUT"
                        f"({age_sec:.3f}>"
                        f"{slot.timeout_sec:.3f})"
                    )
                ],
            )

        return GateResult(
            True,
            [],
        )

    def _evaluate_synchronized_state(
        self,
    ) -> GateResult:
        message = self._state_inputs[
            "synchronized_state"
        ].message

        reasons: list[str] = []

        if not message.joint_state_valid:
            reasons.append(
                "JOINT_STATE_INVALID"
            )

        if not message.imu_valid:
            reasons.append(
                "IMU_INVALID"
            )

        if not message.synchronized:
            reasons.append(
                "STATE_INPUTS_NOT_SYNCHRONIZED"
            )

        if len(message.joint_names) != 25:
            reasons.append(
                "JOINT_COUNT_INVALID"
            )

        return GateResult(
            len(reasons) == 0,
            reasons,
        )

    def _evaluate_power_state(
        self,
    ) -> GateResult:
        message = self._state_inputs[
            "power_state"
        ].message

        reasons: list[str] = []

        if not message.input_fresh:
            reasons.append(
                "POWER_INPUT_STALE"
            )

        if not message.state_valid:
            reasons.append(
                "POWER_STATE_INVALID"
            )

        if (
            message.health_state
            != PowerState.HEALTH_NORMAL
        ):
            reasons.append(
                "POWER_HEALTH_NOT_NORMAL"
                f"({message.health_state})"
            )

        return GateResult(
            len(reasons) == 0,
            reasons,
        )

    def _evaluate_state_gate(
        self,
        input_name: str,
        now_sec: float,
    ) -> GateResult:
        slot = self._state_inputs[
            input_name
        ]

        watchdog = self._evaluate_watchdog(
            slot,
            now_sec,
        )

        if not watchdog.passed:
            return watchdog

        evaluators = {
            "synchronized_state":
                self._evaluate_synchronized_state,
            "power_state":
                self._evaluate_power_state,
        }

        return evaluators[
            input_name
        ]()

    def _evaluate_candidate_command(
        self,
        now_sec: float,
    ) -> tuple[
        GateResult,
        int,
        Optional[float],
    ]:
        slot = self._candidate_command

        reasons: list[str] = []

        publisher_count = self.count_publishers(
            self._candidate_command_topic
        )

        if publisher_count != 1:
            reasons.append(
                "PUBLISHER_COUNT_NOT_ONE"
                f"({publisher_count})"
            )

        watchdog = self._evaluate_watchdog(
            slot,
            now_sec,
        )

        reasons.extend(
            watchdog.reasons
        )

        message = slot.message

        if message is not None:
            joint_names = list(
                message.joint_names
            )

            if (
                len(joint_names)
                != self._expected_candidate_size
            ):
                reasons.append(
                    "JOINT_NAME_LENGTH_INVALID"
                    f"({len(joint_names)}!="
                    f"{self._expected_candidate_size})"
                )

            if len(set(joint_names)) != len(joint_names):
                reasons.append(
                    "DUPLICATE_JOINT_NAME"
                )

            if set(joint_names) != set(
                EXPECTED_ACTUATED_JOINTS
            ):
                reasons.append(
                    "JOINT_SET_INVALID"
                )

            float_arrays = {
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
            }

            for field_name, values in (
                float_arrays.items()
            ):
                if (
                    len(values)
                    != self._expected_candidate_size
                ):
                    reasons.append(
                        f"{field_name.upper()}_LENGTH_INVALID"
                        f"({len(values)}!="
                        f"{self._expected_candidate_size})"
                    )
                    continue

                for index, value in enumerate(
                    values
                ):
                    if not math.isfinite(
                        float(value)
                    ):
                        reasons.append(
                            f"{field_name.upper()}_NONFINITE"
                            f"({index})"
                        )

            if (
                len(message.enabled)
                != self._expected_candidate_size
            ):
                reasons.append(
                    "ENABLED_LENGTH_INVALID"
                    f"({len(message.enabled)}!="
                    f"{self._expected_candidate_size})"
                )

            if (
                len(message.kp)
                == self._expected_candidate_size
            ):
                for index, value in enumerate(
                    message.kp
                ):
                    if (
                        math.isfinite(float(value))
                        and float(value) < 0.0
                    ):
                        reasons.append(
                            f"KP_NEGATIVE({index})"
                        )

            if (
                len(message.kd)
                == self._expected_candidate_size
            ):
                for index, value in enumerate(
                    message.kd
                ):
                    if (
                        math.isfinite(float(value))
                        and float(value) < 0.0
                    ):
                        reasons.append(
                            f"KD_NEGATIVE({index})"
                        )

            if (
                len(message.feedforward_torque)
                == self._expected_candidate_size
                and len(joint_names)
                == self._expected_candidate_size
                and len(set(joint_names))
                == self._expected_candidate_size
                and set(joint_names)
                == set(EXPECTED_ACTUATED_JOINTS)
            ):
                message_index = {
                    joint_name: index
                    for index, joint_name
                    in enumerate(joint_names)
                }

                for expected_index, joint_name in enumerate(
                    EXPECTED_ACTUATED_JOINTS
                ):
                    value = float(
                        message.feedforward_torque[
                            message_index[joint_name]
                        ]
                    )

                    if not math.isfinite(value):
                        continue

                    limit = (
                        self._candidate_effort_abs_limits_nm[
                            expected_index
                        ]
                    )

                    if (
                        abs(value)
                        > limit + 1.0e-12
                    ):
                        reasons.append(
                            "FEEDFORWARD_TORQUE_LIMIT_EXCEEDED"
                            f"({joint_name},"
                            f"{value:.6f},"
                            f"{limit:.6f})"
                        )

        return (
            GateResult(
                len(reasons) == 0,
                reasons,
            ),
            publisher_count,
            self._slot_age(
                slot,
                now_sec,
            ),
        )

    def _shutdown_inhibit_status_summary(
        self,
        now_sec: float,
    ) -> dict[str, Any]:
        slot = self._shutdown_inhibit_status

        payload = (
            slot.message
            if isinstance(
                slot.message,
                dict,
            )
            else {}
        )

        return {
            "topic":
                self._shutdown_inhibit_status_topic,

            "policy":
                "ONLY_CLEAR_PASSES",

            "timeout_sec":
                slot.timeout_sec,

            "message_count":
                slot.message_count,

            "receive_age_sec":
                self._slot_age(
                    slot,
                    now_sec,
                ),

            "parse_error":
                self._shutdown_inhibit_status_parse_error,

            "schema_version":
                payload.get(
                    "schema_version"
                ),

            "state":
                payload.get(
                    "state"
                ),

            "request_received":
                payload.get(
                    "request_received"
                ),

            "shutdown_motion_inhibit":
                payload.get(
                    "shutdown_motion_inhibit"
                ),

            "motion_allowed":
                payload.get(
                    "motion_allowed"
                ),
        }

    def _evaluate_snapshot(
        self,
        now_sec: Optional[float] = None,
    ) -> SafetySnapshot:
        if now_sec is None:
            now_sec = (
                self._steady_now_sec()
            )

        state_results = {
            name:
                self._evaluate_state_gate(
                    name,
                    now_sec,
                )
            for name
            in self._state_inputs
        }

        state_results[
            "joint_limit_status"
        ] = (
            self._evaluate_joint_limit_status(
                now_sec
            )
        )

        state_results[
            "effort_limit_status"
        ] = (
            self._evaluate_effort_limit_status(
                now_sec
            )
        )

        state_results[
            "thermal_status"
        ] = (
            self._evaluate_thermal_status(
                now_sec
            )
        )

        state_results[
            "estop_status"
        ] = (
            self._evaluate_estop_status(
                now_sec
            )
        )

        state_results[
            "shutdown_inhibit_status"
        ] = (
            self._evaluate_shutdown_inhibit_status(
                now_sec
            )
        )

        state_preconditions_met = all(
            result.passed
            for result
            in state_results.values()
        )

        (
            candidate_result,
            candidate_publisher_count,
            candidate_age_sec,
        ) = self._evaluate_candidate_command(
            now_sec
        )

        ready_for_authorization = (
            state_preconditions_met
            and candidate_result.passed
        )

        return SafetySnapshot(
            state_results=
                state_results,
            candidate_result=
                candidate_result,
            state_preconditions_met=
                state_preconditions_met,
            ready_for_authorization=
                ready_for_authorization,
            candidate_publisher_count=
                candidate_publisher_count,
            candidate_age_sec=
                candidate_age_sec,
        )

    def _snapshot_reasons(
        self,
        snapshot: SafetySnapshot,
    ) -> list[str]:
        reasons = [
            f"{name}:{reason}"
            for name, result
            in snapshot.state_results.items()
            for reason
            in result.reasons
        ]

        reasons.extend(
            f"candidate:{reason}"
            for reason
            in snapshot.candidate_result.reasons
        )

        return reasons

    def _on_set_authorization(
        self,
        request: SetBool.Request,
        response: SetBool.Response,
    ) -> SetBool.Response:
        if not self._impedance_reference_output_enabled:
            response.success = False

            response.message = (
                "Arm request rejected: "
                "impedance reference output is disabled "
                "during command-path migration."
            )

            return response
        
        if not request.data:
            self._command_authorized = False
            self._force_authorized = False
            self._authorization_sequence += 1

            self._publish_disabled_output()

            response.success = True

            response.message = (
                "Command authorization disabled. "
                "Zero output is active."
            )

            return response

        if self._fault_latched:
            response.success = False

            response.message = (
                "Arm request rejected: "
                "fault is latched. "
                "Reset faults first."
            )

            return response

        snapshot = (
            self._evaluate_snapshot()
        )

        if not snapshot.ready_for_authorization:
            reasons = (
                self._snapshot_reasons(
                    snapshot
                )
            )

            response.success = False

            response.message = (
                "Arm request rejected: "
                + ",".join(reasons)
            )

            return response

        self._command_authorized = True
        self._force_authorized = False
        self._authorization_sequence += 1

        response.success = True

        response.message = (
            "Command authorization enabled for "
            "safe joint impedance references."
        )

        return response

    def _force_authorization_result(
        self,
        snapshot: SafetySnapshot,
    ) -> GateResult:
        """
        Simulation-development force path.

        Bypassed in safety_profile=simulation:
        - synchronized-state freshness/validity
        - battery/power freshness/validity
        - joint-limit freshness/warning/violation
        - effort-limit freshness/warning/violation
        - thermal freshness/warning/critical
        - E-stop freshness / missing heartbeat

        Still enforced:
        - simulation profile
        - impedance output must be enabled
        - candidate command must remain structurally valid and fresh
        - a FRESH explicitly asserted E-stop condition still blocks
        """

        reasons: list[str] = []

        # --------------------------------------------------------------
        # Never permit this override outside MuJoCo/simulation profile.
        # --------------------------------------------------------------
        if self._safety_profile != "simulation":
            reasons.append(
                "FORCE_AUTHORIZATION_SIMULATION_ONLY"
            )

        if not self._impedance_reference_output_enabled:
            reasons.append(
                "IMPEDANCE_REFERENCE_OUTPUT_DISABLED"
            )

        # --------------------------------------------------------------
        # Candidate validity remains mandatory.
        #
        # This protects:
        #   - exactly one publisher
        #   - freshness
        #   - correct 23-joint structure
        #   - finite values
        #   - valid gains/enables/etc. according to existing evaluator
        # --------------------------------------------------------------
        if not snapshot.candidate_result.passed:
            reasons.extend(
                f"CANDIDATE:{reason}"
                for reason
                in snapshot.candidate_result.reasons
            )

        # --------------------------------------------------------------
        # Simulation force mode deliberately ignores a STALE or missing
        # E-stop heartbeat.
        #
        # However, if a fresh E-stop message explicitly reports ACTIVE,
        # RESET_REQUIRED, HARDWARE_FAULT, or INVALID, retain that stop.
        # --------------------------------------------------------------
        now_sec = self._steady_now_sec()

        estop_slot = self._estop_status

        estop_age_sec = self._slot_age(
            estop_slot,
            now_sec,
        )

        estop_is_fresh = (
            estop_slot.receive_time_sec is not None
            and estop_age_sec is not None
            and estop_age_sec <= estop_slot.timeout_sec
        )

        if (
            estop_is_fresh
            and isinstance(
                estop_slot.message,
                dict,
            )
        ):
            estop_status = (
                estop_slot.message.get(
                    "estop_status"
                )
            )

            if estop_status == ESTOP_STATUS_ACTIVE:
                reasons.append(
                    "FRESH_ESTOP_ACTIVE"
                )

            elif (
                estop_status
                == ESTOP_STATUS_RESET_REQUIRED
            ):
                reasons.append(
                    "FRESH_ESTOP_RESET_REQUIRED"
                )

            elif (
                estop_status
                == ESTOP_STATUS_HARDWARE_FAULT
            ):
                reasons.append(
                    "FRESH_ESTOP_HARDWARE_FAULT"
                )

            elif (
                estop_status
                == ESTOP_STATUS_INVALID
            ):
                reasons.append(
                    "FRESH_ESTOP_INVALID"
                )

        return GateResult(
            len(reasons) == 0,
            reasons,
        )
        
    def _on_set_force_authorization(
        self,
        request: SetBool.Request,
        response: SetBool.Response,
    ) -> SetBool.Response:

        # --------------------------------------------------------------
        # Explicit force-mode disarm.
        # --------------------------------------------------------------
        if not request.data:
            self._command_authorized = False
            self._force_authorized = False
            self._authorization_sequence += 1

            self._publish_disabled_output()

            response.success = True
            response.message = (
                "SIMULATION FORCE authorization disabled. "
                "Disabled impedance reference is active."
            )

            return response

        # --------------------------------------------------------------
        # Force authorization is evaluated independently of historical
        # normal-path safety latches.
        # --------------------------------------------------------------
        snapshot = self._evaluate_snapshot()

        force_result = (
            self._force_authorization_result(
                snapshot
            )
        )

        if not force_result.passed:
            response.success = False
            response.message = (
                "Force-arm request rejected: "
                + ",".join(
                    force_result.reasons
                )
            )

            return response

        # --------------------------------------------------------------
        # We reached here only if:
        #   - profile == simulation
        #   - impedance output enabled
        #   - candidate command valid
        #   - no fresh explicitly asserted E-stop
        #
        # Therefore historical latches caused by stale simulation
        # supervision are deliberately cleared for DEVELOPMENT FORCE mode.
        # --------------------------------------------------------------
        if self._fault_latched:
            previous_fault_reasons = list(
                self._fault_reasons
            )

            self.get_logger().warning(
                "SIMULATION DEVELOPMENT FORCE is clearing "
                "the historical command-gate fault latch. "
                "Previous fault reasons: "
                + (
                    ",".join(
                        previous_fault_reasons
                    )
                    if previous_fault_reasons
                    else "<none>"
                )
            )

            self._fault_latched = False
            self._fault_reasons = []

        self._command_authorized = True
        self._force_authorized = True
        self._authorization_sequence += 1

        response.success = True
        response.message = (
            "SIMULATION DEVELOPMENT FORCE authorization enabled. "
            "Stale synchronized-state, power/battery, joint-limit, "
            "effort-limit, thermal, and E-stop supervision are bypassed. "
            "Candidate-command validation remains enforced. "
            "A fresh explicitly asserted E-stop remains enforced."
        )

        self.get_logger().warning(
            "==================================================== "
            "SIMULATION DEVELOPMENT FORCE COMMAND PATH ACTIVE "
            "===================================================="
        )

        return response

    def _on_reset_faults(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        del request

        if self._command_authorized:
            response.success = False
            response.message = (
                "Fault reset rejected while armed. "
                "Disarm first."
            )
            return response

        snapshot = self._evaluate_snapshot()

        # Production reset remains fail-closed on the complete normal
        # authorization contract. In simulation, a fault produced while
        # using the explicit force-authorization path may be cleared once
        # the force path's non-bypassable prerequisites are healthy again.
        # This clears only the latch; it never arms the command path.
        if self._safety_profile == "simulation":
            force_result = self._force_authorization_result(
                snapshot
            )

            if not force_result.passed:
                response.success = False
                response.message = (
                    "Fault reset rejected: simulation force-path "
                    "prerequisites are not healthy: "
                    + ",".join(force_result.reasons)
                )
                return response

            reset_basis = "SIMULATION_FORCE_PATH_HEALTHY"

        else:
            if not snapshot.ready_for_authorization:
                response.success = False
                response.message = (
                    "Fault reset rejected: production safety "
                    "preconditions are not healthy."
                )
                return response

            reset_basis = "PRODUCTION_NORMAL_PATH_HEALTHY"

        self._fault_latched = False
        self._fault_reasons = []
        self._force_authorized = False

        response.success = True
        response.message = (
            "Safety fault latch cleared while DISARMED; "
            f"reset_basis={reset_basis}. "
            "Command authorization remains disabled."
        )

        return response

    def _publish_disabled_output(
        self,
    ) -> None:
        message = JointImpedanceCommand()

        message.header.stamp = (
            self.get_clock().now().to_msg()
        )

        message.sequence = (
            self._output_sequence
        )

        message.joint_names = list(
            EXPECTED_ACTUATED_JOINTS
        )

        message.desired_position = [
            0.0
            for _ in EXPECTED_ACTUATED_JOINTS
        ]

        message.desired_velocity = [
            0.0
            for _ in EXPECTED_ACTUATED_JOINTS
        ]

        message.feedforward_torque = [
            0.0
            for _ in EXPECTED_ACTUATED_JOINTS
        ]

        message.kp = [
            0.0
            for _ in EXPECTED_ACTUATED_JOINTS
        ]

        message.kd = [
            0.0
            for _ in EXPECTED_ACTUATED_JOINTS
        ]

        message.enabled = [
            False
            for _ in EXPECTED_ACTUATED_JOINTS
        ]

        self._final_command_publisher.publish(
            message
        )

        self._output_sequence += 1


    def _publish_authorized_output(
        self,
        snapshot: SafetySnapshot,
    ) -> None:
        if not self._impedance_reference_output_enabled:
            self._publish_disabled_output()
            return

        if self._candidate_command.message is None:
            self._publish_disabled_output()
            return

        # ==========================================================
        # SIMULATION AUTO-PASSTHROUGH
        # ==========================================================
        if self._safety_profile == "simulation":

            # We keep only candidate-command validity.
            #
            # E-stop, thermal, battery/power, joint limit,
            # effort limit, synchronized state, etc. do not
            # inhibit this MuJoCo development path.
            if not snapshot.candidate_result.passed:
                self._publish_disabled_output()
                return

        # ==========================================================
        # PRODUCTION / REAL ROBOT
        # ==========================================================
        else:

            if self._force_authorized:
                force_result = (
                    self._force_authorization_result(
                        snapshot
                    )
                )

                if not force_result.passed:
                    self._publish_disabled_output()
                    return

            elif not snapshot.ready_for_authorization:
                self._publish_disabled_output()
                return

        source = self._candidate_command.message

        message = JointImpedanceCommand()

        message.header.stamp = source.header.stamp
        message.header.frame_id = source.header.frame_id

        message.sequence = source.sequence

        message.joint_names = list(
            source.joint_names
        )

        message.desired_position = list(
            source.desired_position
        )

        message.desired_velocity = list(
            source.desired_velocity
        )

        message.feedforward_torque = list(
            source.feedforward_torque
        )

        message.kp = list(
            source.kp
        )

        message.kd = list(
            source.kd
        )

        message.enabled = list(
            source.enabled
        )

        self._final_command_publisher.publish(
            message
        )

        self._output_sequence += 1
        
    def _update_state_machine(
        self,
        snapshot: SafetySnapshot,
    ) -> None:

        # ==========================================================
        # MUJOCO / SIMULATION DEVELOPMENT MODE
        #
        # No manual authorization.
        # No safety-state freshness authorization.
        #
        # A valid candidate command is automatically passed through.
        # ==========================================================
        if self._safety_profile == "simulation":

            self._fault_latched = False
            self._fault_reasons = []

            self._force_authorized = False

            shutdown_result = (
                snapshot.state_results.get(
                    "shutdown_inhibit_status"
                )
            )

            shutdown_clear = (
                shutdown_result is not None
                and shutdown_result.passed
            )

            self._command_authorized = (
                snapshot.candidate_result.passed
                and shutdown_clear
            )

            return

        # ==========================================================
        # PRODUCTION / REAL ROBOT
        #
        # Preserve the original fail-closed behavior.
        # ==========================================================
        if not self._command_authorized:
            return

        if self._force_authorized:
            force_result = (
                self._force_authorization_result(
                    snapshot
                )
            )

            if force_result.passed:
                return

            self._command_authorized = False
            self._force_authorized = False
            self._fault_latched = True
            self._fault_reasons = list(
                force_result.reasons
            )
            self._authorization_sequence += 1

            self.get_logger().error(
                "SIMULATION FORCE authorization "
                "fault latched: "
                + ",".join(
                    self._fault_reasons
                )
            )

            return

        if not snapshot.ready_for_authorization:
            self._command_authorized = False
            self._fault_latched = True

            self._fault_reasons = (
                self._snapshot_reasons(
                    snapshot
                )
            )

            self._authorization_sequence += 1

            self.get_logger().error(
                "Safety fault latched while armed: "
                + ",".join(
                    self._fault_reasons
                )
            )

    def _current_mode(
        self,
        snapshot: SafetySnapshot,
    ) -> str:
        if self._fault_latched:
            return (
                self.MODE_FAULT_LATCHED
            )

        if (
            self._command_authorized
            and self._force_authorized
        ):
            return (
                self.MODE_ARMED_FORCE_REFERENCE
            )

        if self._command_authorized:
            return (
                self.MODE_ARMED_SAFE_REFERENCE
            )

        if snapshot.ready_for_authorization:
            return (
                self.MODE_DISARMED_READY
            )

        return (
            self.MODE_DISARMED_INHIBITED
        )

    def _evaluate_publish_and_output(
        self,
    ) -> None:
        now_sec = self._steady_now_sec()

        snapshot = (
            self._evaluate_snapshot(
                now_sec
            )
        )

        self._update_state_machine(
            snapshot
        )

        if self._command_authorized:
            self._publish_authorized_output(
                snapshot
            )
        else:
            self._publish_disabled_output()

        mode = self._current_mode(
            snapshot
        )

        inhibit_reasons = (
            self._snapshot_reasons(
                snapshot
            )
        )

        payload = {
            "schema_version": 9,

            "node":
                self.get_fully_qualified_name(),

            "safety_profile":
                self._safety_profile,

            "mode":
                mode,

            "command_authorized":
                self._command_authorized,

            "force_authorized":
                self._force_authorized,

            "force_authorization_service":
                self._force_authorization_service_name,


            "fault_latched":
                self._fault_latched,

            "fault_reasons":
                self._fault_reasons,

            "authorization_sequence":
                self._authorization_sequence,

            "output_sequence":
                self._output_sequence,

            "authorization_preconditions_met":
                snapshot.state_preconditions_met,

            "candidate_ready_for_authorization":
                snapshot.ready_for_authorization,

            "candidate_command_valid":
                snapshot.candidate_result.passed,

            "candidate_command_reasons":
                snapshot.candidate_result.reasons,

            "candidate_publisher_count":
                snapshot.candidate_publisher_count,

            "candidate_command_age_sec":
                snapshot.candidate_age_sec,

            "candidate_command_subscription_created":
                True,

            "final_command_publisher_created":
                True,

            "final_command_topic":
                self._final_command_topic,

            "final_output_profile":
                "IMPEDANCE_REFERENCE_GATED",

            "impedance_reference_output_enabled":
                self._impedance_reference_output_enabled,

            "expected_candidate_size":
                self._expected_candidate_size,

            "controller_activation_requested":
                False,

            "joint_limit_policy":
                "ONLY_OK_PASSES",

            "joint_limit_status":
                self._joint_limit_status_summary(
                    now_sec
                ),

            "effort_limit_policy":
                "ONLY_OK_PASSES",

            "effort_limit_status":
                self._effort_limit_status_summary(
                    now_sec
                ),

            "thermal_policy":
                "ONLY_OK_PASSES",

            "thermal_status":
                self._thermal_status_summary(
                    now_sec
                ),

            "estop_policy":
                "ONLY_ESTOP_CLEAR_PASSES",

            "estop_status":
                self._estop_status_summary(
                    now_sec
                ),

            "shutdown_inhibit_policy":
                "ONLY_CLEAR_PASSES",

            "shutdown_inhibit_status":
                self._shutdown_inhibit_status_summary(
                    now_sec
                ),

            "state_gate_results": {
                name: {
                    "passed":
                        result.passed,
                    "reasons":
                        result.reasons,
                }
                for name, result
                in snapshot.state_results.items()
            },

            "inhibit_reasons":
                inhibit_reasons,

            "uptime_sec":
                max(
                    0.0,
                    (
                        now_sec
                        - self._start_time_sec
                    ),
                ),

            "status_message":
                (
                    "SIMULATION FORCE impedance reference active."
                    if (
                        self._command_authorized
                        and self._force_authorized
                    )
                    else (
                        "Authorized safe impedance reference active."
                        if self._command_authorized
                        else
                        "Disarmed or inhibited; "
                        "disabled impedance reference active."
                    )
                ),
        }

        status_message = String()

        status_message.data = json.dumps(
            payload,
            separators=(",", ":"),
            sort_keys=True,
        )

        self._status_publisher.publish(
            status_message
        )

        self._publish_diagnostics(
            mode=mode,
            snapshot=snapshot,
            inhibit_reasons=
                inhibit_reasons,
        )

    def _publish_diagnostics(
        self,
        *,
        mode: str,
        snapshot: SafetySnapshot,
        inhibit_reasons: list[str],
    ) -> None:
        status = DiagnosticStatus()

        if self._fault_latched:
            status.level = (
                DiagnosticStatus.ERROR
            )

        elif snapshot.ready_for_authorization:
            status.level = (
                DiagnosticStatus.OK
            )

        else:
            status.level = (
                DiagnosticStatus.WARN
            )

        status.name = (
            "humanoid/command_safety_gate"
        )

        status.hardware_id = (
            "humanoid_command_path"
        )

        status.message = mode

        status.values = [
            KeyValue(
                key="mode",
                value=mode,
            ),

            KeyValue(
                key="safety_profile",
                value=self._safety_profile,
            ),

            KeyValue(
                key="command_authorized",
                value=str(
                    self._command_authorized
                ).lower(),
            ),

            KeyValue(
                key="force_authorized",
                value=str(
                    self._force_authorized
                ).lower(),
            ),


            KeyValue(
                key="fault_latched",
                value=str(
                    self._fault_latched
                ).lower(),
            ),

            KeyValue(
                key="ready_for_authorization",
                value=str(
                    snapshot.ready_for_authorization
                ).lower(),
            ),

            KeyValue(
                key="final_output_profile",
                value="IMPEDANCE_REFERENCE_GATED",
            ),

            KeyValue(
                key="controller_activation_requested",
                value="false",
            ),

            KeyValue(
                key="joint_limit_policy",
                value="ONLY_OK_PASSES",
            ),

            KeyValue(
                key="joint_limit_gate_passed",
                value=str(
                    snapshot.state_results[
                        "joint_limit_status"
                    ].passed
                ).lower(),
            ),

            KeyValue(
                key="joint_limit_gate_reasons",
                value=",".join(
                    snapshot.state_results[
                        "joint_limit_status"
                    ].reasons
                ),
            ),

            KeyValue(
                key="effort_limit_policy",
                value="ONLY_OK_PASSES",
            ),

            KeyValue(
                key="effort_limit_gate_passed",
                value=str(
                    snapshot.state_results[
                        "effort_limit_status"
                    ].passed
                ).lower(),
            ),

            KeyValue(
                key="effort_limit_gate_reasons",
                value=",".join(
                    snapshot.state_results[
                        "effort_limit_status"
                    ].reasons
                ),
            ),

            KeyValue(
                key="thermal_policy",
                value="ONLY_OK_PASSES",
            ),

            KeyValue(
                key="thermal_gate_passed",
                value=str(
                    snapshot.state_results[
                        "thermal_status"
                    ].passed
                ).lower(),
            ),

            KeyValue(
                key="thermal_gate_reasons",
                value=",".join(
                    snapshot.state_results[
                        "thermal_status"
                    ].reasons
                ),
            ),

            KeyValue(
                key="estop_policy",
                value="ONLY_ESTOP_CLEAR_PASSES",
            ),

            KeyValue(
                key="estop_gate_passed",
                value=str(
                    snapshot.state_results[
                        "estop_status"
                    ].passed
                ).lower(),
            ),

            KeyValue(
                key="estop_gate_reasons",
                value=",".join(
                    snapshot.state_results[
                        "estop_status"
                    ].reasons
                ),
            ),

            KeyValue(
                key="inhibit_reasons",
                value=",".join(
                    inhibit_reasons
                ),
            ),
        ]

        message = DiagnosticArray()

        message.header.stamp = (
            self.get_clock().now().to_msg()
        )

        message.status = [
            status
        ]

        self._diagnostics_publisher.publish(
            message
        )


def main(
    args: Optional[list[str]] = None,
) -> None:
    rclpy.init(
        args=args
    )

    node: Optional[
        CommandSafetyGateNode
    ] = None

    try:
        node = (
            CommandSafetyGateNode()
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
