#!/usr/bin/env python3

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import rclpy
import yaml
from ament_index_python.packages import get_package_share_directory
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from std_msgs.msg import String


STATUS_UNKNOWN = 0
STATUS_CLEAR = 1
STATUS_ACTIVE = 2
STATUS_RESET_REQUIRED = 3
STATUS_HARDWARE_FAULT = 4
STATUS_INVALID = 5


STATUS_NAMES = {
    STATUS_UNKNOWN: "UNKNOWN",
    STATUS_CLEAR: "CLEAR",
    STATUS_ACTIVE: "ACTIVE",
    STATUS_RESET_REQUIRED: "RESET_REQUIRED",
    STATUS_HARDWARE_FAULT: "HARDWARE_FAULT",
    STATUS_INVALID: "INVALID",
}


EXPECTED_STATUS_CONTRACT = {
    "unknown": STATUS_UNKNOWN,
    "clear": STATUS_CLEAR,
    "active": STATUS_ACTIVE,
    "reset_required": STATUS_RESET_REQUIRED,
    "hardware_fault": STATUS_HARDWARE_FAULT,
    "invalid": STATUS_INVALID,
}


REQUIRED_INPUT_FIELDS = (
    "schema_version",
    "sequence",
    "source",
    "source_class",
    "source_valid",
    "communication_ok",
    "hardware_estop_active",
    "hardware_reset_required",
    "hardware_latched",
)


BOOLEAN_REQUIRED_FIELDS = (
    "source_valid",
    "communication_ok",
    "hardware_estop_active",
    "hardware_reset_required",
    "hardware_latched",
)


OPTIONAL_BOOLEAN_FIELDS = (
    "channel_a_healthy",
    "channel_b_healthy",
    "safety_controller_healthy",
    "actuator_power_permitted",
    "contactor_feedback_closed",
)


ALLOWED_SOURCE_CLASSES = {
    "TEST",
    "PRODUCTION",
}


class EstopSupervisorNode(Node):
    def __init__(self) -> None:
        super().__init__("estop_supervisor_node")

        self.declare_parameter(
            "estop_state_topic",
            "/humanoid/hardware/estop_state",
        )
        self.declare_parameter(
            "estop_status_topic",
            "/humanoid/safety/estop_status",
        )
        self.declare_parameter(
            "diagnostics_topic",
            "/diagnostics",
        )
        self.declare_parameter("contract_path", "")
        self.declare_parameter(
            "safety_profile",
            "production",
        )

        # Software-development watchdog only.
        #
        # This is NOT a production-qualified E-stop timing requirement.
        # The production timeout remains null in estop_safety_contract.yaml
        # until the real hardware path is characterized.
        self.declare_parameter("state_timeout_sec", 1.0)

        self.declare_parameter("publish_period_sec", 0.10)

        self._estop_state_topic = str(
            self.get_parameter("estop_state_topic").value
        )
        self._estop_status_topic = str(
            self.get_parameter("estop_status_topic").value
        )
        self._diagnostics_topic = str(
            self.get_parameter("diagnostics_topic").value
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

        self._state_timeout_sec = float(
            self.get_parameter("state_timeout_sec").value
        )
        self._publish_period_sec = float(
            self.get_parameter("publish_period_sec").value
        )

        if (
            not math.isfinite(self._state_timeout_sec)
            or self._state_timeout_sec <= 0.0
        ):
            raise ValueError(
                "state_timeout_sec must be finite and > 0"
            )

        if (
            not math.isfinite(self._publish_period_sec)
            or self._publish_period_sec <= 0.0
        ):
            raise ValueError(
                "publish_period_sec must be finite and > 0"
            )

        requested_contract = str(
            self.get_parameter("contract_path").value
        ).strip()

        if requested_contract:
            self._contract_path = Path(requested_contract)
        else:
            self._contract_path = (
                Path(get_package_share_directory("humanoid_safety"))
                / "config"
                / "estop_safety_contract.yaml"
            )

        # Receipt freshness must not depend on /clock or simulation time.
        self._steady_clock = Clock(
            clock_type=ClockType.STEADY_TIME
        )

        self._contract: dict[str, Any] = {}
        self._contract_valid = False
        self._contract_errors: list[str] = []

        self._production_qualification: dict[str, bool] = {}
        self._required_qualification_flags: list[str] = []
        self._production_required_fields: list[str] = []

        self._latest_payload: dict[str, Any] | None = None
        self._latest_receive_steady_ns: int | None = None
        self._input_message_count = 0
        self._parse_error = ""
        self._output_sequence = 0

        # Load and validate the safety contract before the node begins evaluating input.
        self._load_contract()

        self._status_publisher = self.create_publisher(
            String,
            self._estop_status_topic,
            10,
        )

        self._diagnostics_publisher = self.create_publisher(
            DiagnosticArray,
            self._diagnostics_topic,
            10,
        )

        self._state_subscription = self.create_subscription(
            String,
            self._estop_state_topic,
            self._on_estop_state,
            10,
        )

        self._timer = self.create_timer(
            self._publish_period_sec,
            self._on_timer,
            clock=self._steady_clock,
        )

        if self._contract_valid:
            self.get_logger().info(
                "Loaded E-stop safety contract."
            )
        else:
            self.get_logger().error(
                "E-stop safety contract invalid: "
                + ",".join(self._contract_errors)
            )

        self.get_logger().warning(
            "E-stop supervisor is passive only. "
            "It cannot reset the physical E-stop, "
            "close the main contactor, enable actuator power, "
            "activate controllers, or publish motor commands."
        )

    # ------------------------------------------------------------------
    # Contract loading / validation
    # ------------------------------------------------------------------

    def _load_contract(self) -> None:
        errors: list[str] = []

        if not self._contract_path.is_file():
            self._contract_errors = [
                "CONTRACT_FILE_MISSING"
            ]
            return

        try:
            with self._contract_path.open(
                "r",
                encoding="utf-8",
            ) as stream:
                loaded = yaml.safe_load(stream)
        except Exception as exc:
            self._contract_errors = [
                f"CONTRACT_PARSE_ERROR:{type(exc).__name__}"
            ]
            return

        if not isinstance(loaded, dict):
            self._contract_errors = [
                "CONTRACT_ROOT_NOT_MAPPING"
            ]
            return

        contract = loaded.get("estop_safety_contract")

        if not isinstance(contract, dict):
            self._contract_errors = [
                "ESTOP_CONTRACT_SECTION_MISSING"
            ]
            return

        self._contract = contract

        if contract.get("schema_version") != 1:
            errors.append(
                "UNSUPPORTED_CONTRACT_SCHEMA"
            )

        status_contract = contract.get("status")

        if not isinstance(status_contract, dict):
            errors.append(
                "STATUS_CONTRACT_MISSING"
            )
        elif status_contract != EXPECTED_STATUS_CONTRACT:
            errors.append(
                "STATUS_CONTRACT_MISMATCH"
            )

        policy = contract.get("policy")

        if not isinstance(policy, dict):
            errors.append(
                "POLICY_SECTION_MISSING"
            )
        else:
            if (
                policy.get("name")
                != "ONLY_ESTOP_CLEAR_PASSES"
            ):
                errors.append(
                    "POLICY_NAME_INVALID"
                )

            if (
                policy.get("passing_status")
                != STATUS_CLEAR
            ):
                errors.append(
                    "PASSING_STATUS_INVALID"
                )

            if policy.get("fail_closed") is not True:
                errors.append(
                    "FAIL_CLOSED_POLICY_DISABLED"
                )

        architecture = contract.get("architecture")

        if not isinstance(architecture, dict):
            errors.append(
                "ARCHITECTURE_SECTION_MISSING"
            )
        else:
            if (
                architecture.get(
                    "hardware_estop_independent_of_ros"
                )
                is not True
            ):
                errors.append(
                    "HARDWARE_ESTOP_NOT_INDEPENDENT"
                )

            if (
                architecture.get(
                    "ros_is_supervisory_only"
                )
                is not True
            ):
                errors.append(
                    "ROS_NOT_SUPERVISORY_ONLY"
                )

            forbidden_true = (
                "ros_may_reset_physical_estop",
                "ros_may_close_main_contactor",
                "ros_may_enable_actuator_power",
                "automatic_rearm_allowed",
            )

            for key in forbidden_true:
                if architecture.get(key) is not False:
                    errors.append(
                        f"FORBIDDEN_AUTHORITY_ENABLED:{key}"
                    )

        qualification = contract.get(
            "production_qualification"
        )

        if not isinstance(qualification, dict):
            qualification = {}
            errors.append(
                "PRODUCTION_QUALIFICATION_MISSING"
            )

        normalized_qualification: dict[str, bool] = {}

        for key, value in qualification.items():
            if not isinstance(value, bool):
                errors.append(
                    f"QUALIFICATION_FLAG_NOT_BOOLEAN:{key}"
                )
                continue

            normalized_qualification[key] = value

        requirements = contract.get(
            "production_clear_requirements"
        )

        if not isinstance(requirements, dict):
            requirements = {}
            errors.append(
                "PRODUCTION_CLEAR_REQUIREMENTS_MISSING"
            )

        required_flags = requirements.get(
            "required_qualification_flags"
        )

        if not isinstance(required_flags, list):
            required_flags = []
            errors.append(
                "REQUIRED_QUALIFICATION_FLAGS_INVALID"
            )

        clean_required_flags: list[str] = []

        for item in required_flags:
            if (
                not isinstance(item, str)
                or not item
            ):
                errors.append(
                    "QUALIFICATION_FLAG_NAME_INVALID"
                )
                continue

            clean_required_flags.append(item)

            if item not in normalized_qualification:
                errors.append(
                    f"QUALIFICATION_FLAG_MISSING:{item}"
                )

        source_contract = contract.get(
            "source_message_contract"
        )

        if not isinstance(source_contract, dict):
            source_contract = {}
            errors.append(
                "SOURCE_MESSAGE_CONTRACT_MISSING"
            )

        production_fields = source_contract.get(
            "production_required_optional_fields"
        )

        if not isinstance(production_fields, list):
            production_fields = []
            errors.append(
                "PRODUCTION_REQUIRED_FIELDS_INVALID"
            )

        clean_production_fields: list[str] = []

        for item in production_fields:
            if (
                not isinstance(item, str)
                or not item
            ):
                errors.append(
                    "PRODUCTION_FIELD_NAME_INVALID"
                )
                continue

            clean_production_fields.append(item)

        production_limits = contract.get(
            "production_limits"
        )

        if not isinstance(production_limits, dict):
            errors.append(
                "PRODUCTION_LIMITS_MISSING"
            )

        self._production_qualification = (
            normalized_qualification
        )
        self._required_qualification_flags = (
            clean_required_flags
        )
        self._production_required_fields = (
            clean_production_fields
        )

        self._contract_errors = sorted(
            set(errors)
        )
        self._contract_valid = (
            len(self._contract_errors) == 0
        )

    # ------------------------------------------------------------------
    # Input handling
    # ------------------------------------------------------------------

    def _on_estop_state(
        self,
        message: String,
    ) -> None:
        self._input_message_count += 1

        self._latest_receive_steady_ns = (
            self._steady_clock.now().nanoseconds
        )

        self._parse_error = ""

        try:
            payload = json.loads(message.data)
        except (
            json.JSONDecodeError,
            TypeError,
        ) as exc:
            self._latest_payload = None
            self._parse_error = (
                "MALFORMED_JSON:"
                f"{type(exc).__name__}"
            )
            return

        if not isinstance(payload, dict):
            self._latest_payload = None
            self._parse_error = (
                "ROOT_NOT_OBJECT"
            )
            return

        # Keep the last successfully parsed payload so it can be evaluated later.
        self._latest_payload = payload

    def _receipt_age_sec(
        self,
    ) -> float | None:
        if self._latest_receive_steady_ns is None:
            return None

        now_ns = (
            self._steady_clock.now().nanoseconds
        )

        return max(
            0.0,
            (
                now_ns
                - self._latest_receive_steady_ns
            )
            / 1.0e9,
        )

    # ------------------------------------------------------------------
    # Type helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _is_integer(value: Any) -> bool:
        return (
            isinstance(value, int)
            and not isinstance(value, bool)
        )

    @staticmethod
    def _is_finite_number(value: Any) -> bool:
        return (
            not isinstance(value, bool)
            and isinstance(value, (int, float))
            and math.isfinite(float(value))
        )

    # ------------------------------------------------------------------
    # Source validation and observed-state evaluation
    # ------------------------------------------------------------------

    def _evaluate_payload(
        self,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        invalid_reasons: list[str] = []
        hardware_fault_reasons: list[str] = []

        for field in REQUIRED_INPUT_FIELDS:
            if field not in payload:
                invalid_reasons.append(
                    f"MISSING_REQUIRED_FIELD:{field}"
                )

        schema_version = payload.get(
            "schema_version"
        )

        if "schema_version" in payload:
            if not self._is_integer(
                schema_version
            ):
                invalid_reasons.append(
                    "INVALID_FIELD_TYPE:"
                    "schema_version"
                )
            elif schema_version != 1:
                invalid_reasons.append(
                    "UNSUPPORTED_SCHEMA_VERSION"
                )

        sequence = payload.get("sequence")

        if "sequence" in payload:
            if (
                not self._is_integer(sequence)
                or sequence < 0
            ):
                invalid_reasons.append(
                    "INVALID_SEQUENCE"
                )

        source = payload.get("source")

        if "source" in payload:
            if not isinstance(source, str):
                invalid_reasons.append(
                    "INVALID_FIELD_TYPE:source"
                )
            elif not source.strip():
                invalid_reasons.append(
                    "EMPTY_SOURCE"
                )

        source_class = payload.get(
            "source_class"
        )

        if "source_class" in payload:
            if not isinstance(
                source_class,
                str,
            ):
                invalid_reasons.append(
                    "INVALID_FIELD_TYPE:"
                    "source_class"
                )
            elif (
                source_class
                not in ALLOWED_SOURCE_CLASSES
            ):
                invalid_reasons.append(
                    "UNKNOWN_SOURCE_CLASS"
                )

        for field in BOOLEAN_REQUIRED_FIELDS:
            if field not in payload:
                continue

            if not isinstance(
                payload[field],
                bool,
            ):
                invalid_reasons.append(
                    f"INVALID_FIELD_TYPE:{field}"
                )

        if (
            isinstance(
                payload.get("source_valid"),
                bool,
            )
            and payload.get("source_valid")
            is False
        ):
            invalid_reasons.append(
                "SOURCE_VALID_FALSE"
            )

        if (
            isinstance(
                payload.get("communication_ok"),
                bool,
            )
            and payload.get("communication_ok")
            is False
        ):
            invalid_reasons.append(
                "COMMUNICATION_OK_FALSE"
            )

        if "source_timestamp_sec" in payload:
            timestamp = payload.get(
                "source_timestamp_sec"
            )

            if timestamp is not None:
                if (
                    not self._is_finite_number(
                        timestamp
                    )
                    or float(timestamp) < 0.0
                ):
                    invalid_reasons.append(
                        "INVALID_FIELD_TYPE:"
                        "source_timestamp_sec"
                    )

        for field in OPTIONAL_BOOLEAN_FIELDS:
            if field not in payload:
                continue

            value = payload.get(field)

            if (
                value is not None
                and not isinstance(value, bool)
            ):
                invalid_reasons.append(
                    f"INVALID_FIELD_TYPE:{field}"
                )

        # INVALID has highest precedence, so malformed input blocks all other outcomes.
        if invalid_reasons:
            return {
                "observed_status":
                    STATUS_INVALID,
                "invalid_reasons":
                    sorted(set(invalid_reasons)),
                "hardware_fault_reasons": [],
            }

        estop_active = bool(
            payload["hardware_estop_active"]
        )
        reset_required = bool(
            payload["hardware_reset_required"]
        )
        hardware_latched = bool(
            payload["hardware_latched"]
        )

        channel_a = payload.get(
            "channel_a_healthy"
        )
        channel_b = payload.get(
            "channel_b_healthy"
        )

        safety_controller_healthy = (
            payload.get(
                "safety_controller_healthy"
            )
        )

        actuator_power_permitted = (
            payload.get(
                "actuator_power_permitted"
            )
        )

        contactor_feedback_closed = (
            payload.get(
                "contactor_feedback_closed"
            )
        )

        if (
            safety_controller_healthy
            is False
        ):
            hardware_fault_reasons.append(
                "SAFETY_CONTROLLER_UNHEALTHY"
            )

        if channel_a is False:
            hardware_fault_reasons.append(
                "CHANNEL_A_UNHEALTHY"
            )

        if channel_b is False:
            hardware_fault_reasons.append(
                "CHANNEL_B_UNHEALTHY"
            )

        if (
            isinstance(channel_a, bool)
            and isinstance(channel_b, bool)
            and channel_a != channel_b
        ):
            hardware_fault_reasons.append(
                "CHANNEL_DISAGREEMENT"
            )

        if (
            estop_active
            and contactor_feedback_closed
            is True
        ):
            hardware_fault_reasons.append(
                "CONTACTOR_CLOSED_WHILE_"
                "ESTOP_ACTIVE"
            )

        if (
            estop_active
            and actuator_power_permitted
            is True
        ):
            hardware_fault_reasons.append(
                "ACTUATOR_POWER_PERMITTED_"
                "WHILE_ESTOP_ACTIVE"
            )

        if (
            reset_required
            and actuator_power_permitted
            is True
        ):
            hardware_fault_reasons.append(
                "ACTUATOR_POWER_PERMITTED_"
                "WHILE_RESET_REQUIRED"
            )

        if (
            hardware_latched
            and actuator_power_permitted
            is True
        ):
            hardware_fault_reasons.append(
                "ACTUATOR_POWER_PERMITTED_"
                "WHILE_HARDWARE_LATCHED"
            )

        # HARDWARE_FAULT is second-highest precedence and overrides lower-level status.
        if hardware_fault_reasons:
            return {
                "observed_status":
                    STATUS_HARDWARE_FAULT,
                "invalid_reasons": [],
                "hardware_fault_reasons":
                    sorted(
                        set(
                            hardware_fault_reasons
                        )
                    ),
            }

        # ACTIVE outranks RESET_REQUIRED when both conditions are present.
        if estop_active:
            observed_status = STATUS_ACTIVE

        elif (
            reset_required
            or hardware_latched
        ):
            observed_status = (
                STATUS_RESET_REQUIRED
            )

        else:
            observed_status = STATUS_CLEAR

        return {
            "observed_status":
                observed_status,
            "invalid_reasons": [],
            "hardware_fault_reasons": [],
        }

    # ------------------------------------------------------------------
    # Production-clear qualification
    # ------------------------------------------------------------------

    def _global_qualification_reasons(
        self,
    ) -> list[str]:
        reasons: list[str] = []

        for flag in (
            self._required_qualification_flags
        ):
            if (
                self._production_qualification.get(
                    flag
                )
                is not True
            ):
                reasons.append(
                    f"QUALIFICATION_FALSE:{flag}"
                )

        return sorted(set(reasons))

    def _clear_qualification_reasons(
        self,
        payload: dict[str, Any],
    ) -> list[str]:

        if self._safety_profile == "simulation":
            reasons: list[str] = []

            use_sim_time = bool(
                self.get_parameter(
                    "use_sim_time"
                ).value
            )

            if not use_sim_time:
                reasons.append(
                    "SIMULATION_REQUIRES_"
                    "USE_SIM_TIME"
                )

            if (
                self._estop_state_topic
                != "/test/estop/state"
            ):
                reasons.append(
                    "SIMULATION_ESTOP_TOPIC_INVALID"
                )

            if (
                payload.get("source_class")
                != "TEST"
            ):
                reasons.append(
                    "SIMULATION_SOURCE_NOT_TEST"
                )

            if (
                payload.get("source")
                != "fake_estop_hardware_node"
            ):
                reasons.append(
                    "SIMULATION_SOURCE_IDENTITY_INVALID"
                )

            return sorted(
                set(reasons)
            )

        reasons = (
            self._global_qualification_reasons()
        )

        if (
            payload.get("source_class")
            != "PRODUCTION"
        ):
            reasons.append(
                "SOURCE_CLASS_NOT_PRODUCTION"
            )

        for field in (
            self._production_required_fields
        ):
            if (
                field not in payload
                or payload.get(field) is None
            ):
                reasons.append(
                    "PRODUCTION_FIELD_UNAVAILABLE:"
                    f"{field}"
                )

        return sorted(
            set(reasons)
        )
    
    # ------------------------------------------------------------------
    # Status construction
    # ------------------------------------------------------------------

    def _build_payload(
        self,
    ) -> dict[str, Any]:
        self._output_sequence += 1

        receipt_age = (
            self._receipt_age_sec()
        )

        base: dict[str, Any] = {
            "schema_version": 1,
            "node":
                self.get_fully_qualified_name(),
            "contract_path":
                str(self._contract_path),
            "contract_valid":
                self._contract_valid,
            "contract_errors":
                list(self._contract_errors),

            "estop_state_topic":
                self._estop_state_topic,
            "estop_status_topic":
                self._estop_status_topic,

            "input_message_count":
                self._input_message_count,
            "input_received":
                self._latest_receive_steady_ns
                is not None,
            "input_age_sec":
                receipt_age,

            "state_timeout_sec":
                self._state_timeout_sec,
            "state_timeout_is_"
            "production_qualified":
                False,

            "output_sequence":
                self._output_sequence,

            "authorization_policy":
                "ONLY_ESTOP_CLEAR_PASSES",

            "passive_observer": True,

            "command_output_created":
                False,
            "controller_activation_requested":
                False,
            "physical_estop_reset_requested":
                False,
            "contactor_close_requested":
                False,
            "actuator_power_enable_requested":
                False,
            "automatic_rearm_requested":
                False,

            "source":
                None,
            "source_class":
                None,
            "source_sequence":
                None,

            "observed_estop_status":
                STATUS_UNKNOWN,
            "observed_estop_status_name":
                "UNKNOWN",

            "estop_status":
                STATUS_UNKNOWN,
            "estop_status_name":
                "UNKNOWN",

            "passes_estop_gate":
                False,

            "invalid_reasons": [],
            "hardware_fault_reasons": [],
            "qualification_reasons":
                self._global_qualification_reasons(),

            "production_qualification_complete": False,
            "simulation_qualification_complete": False,
        }

        # Invalid contract means fail closed and the supervisor should report INVALID.
        if not self._contract_valid:
            base.update(
                {
                    "observed_estop_status":
                        STATUS_INVALID,
                    "observed_estop_status_name":
                        "INVALID",
                    "estop_status":
                        STATUS_INVALID,
                    "estop_status_name":
                        "INVALID",
                    "invalid_reasons":
                        list(
                            self._contract_errors
                        ),
                }
            )
            return base

        # Before any telemetry arrives, the supervisor reports UNKNOWN at startup.
        if (
            self._latest_receive_steady_ns
            is None
        ):
            base.update(
                {
                    "invalid_reasons": [
                        "NO_ESTOP_STATE_MESSAGE"
                    ],
                }
            )
            return base

        # Steady-clock receipt watchdog ensures stale input is rejected.
        if (
            receipt_age is None
            or receipt_age
            > self._state_timeout_sec
        ):
            base.update(
                {
                    "observed_estop_status":
                        STATUS_INVALID,
                    "observed_estop_status_name":
                        "INVALID",
                    "estop_status":
                        STATUS_INVALID,
                    "estop_status_name":
                        "INVALID",
                    "invalid_reasons": [
                        "ESTOP_STATE_STALE"
                    ],
                }
            )
            return base

        if self._parse_error:
            base.update(
                {
                    "observed_estop_status":
                        STATUS_INVALID,
                    "observed_estop_status_name":
                        "INVALID",
                    "estop_status":
                        STATUS_INVALID,
                    "estop_status_name":
                        "INVALID",
                    "invalid_reasons": [
                        self._parse_error
                    ],
                }
            )
            return base

        payload = self._latest_payload

        if not isinstance(payload, dict):
            base.update(
                {
                    "observed_estop_status":
                        STATUS_INVALID,
                    "observed_estop_status_name":
                        "INVALID",
                    "estop_status":
                        STATUS_INVALID,
                    "estop_status_name":
                        "INVALID",
                    "invalid_reasons": [
                        "NO_VALID_PAYLOAD"
                    ],
                }
            )
            return base

        if isinstance(
            payload.get("source"),
            str,
        ):
            base["source"] = payload.get(
                "source"
            )

        if isinstance(
            payload.get("source_class"),
            str,
        ):
            base["source_class"] = (
                payload.get("source_class")
            )

        if self._is_integer(
            payload.get("sequence")
        ):
            base["source_sequence"] = (
                payload.get("sequence")
            )

        observed = (
            self._evaluate_payload(payload)
        )

        observed_status = int(
            observed["observed_status"]
        )

        effective_status = observed_status

        qualification_reasons = (
            self._global_qualification_reasons()
        )

        production_qualification_complete = False

        # Important rule from 04-05.02: only observed CLEAR can pass the production
        # qualification barrier; other statuses remain visible as-is.
        #
        # Non-CLEAR observed states are preserved.
        #
        # Only observed CLEAR passes through the
        # production qualification barrier.
        if observed_status == STATUS_CLEAR:
            qualification_reasons = (
                self._clear_qualification_reasons(
                    payload
                )
            )

            qualification_complete = (
                len(qualification_reasons) == 0
            )

            if self._safety_profile == "simulation":
                simulation_qualification_complete = (
                    qualification_complete
                )

            else:
                production_qualification_complete = (
                    qualification_complete
                )

            if qualification_complete:
                effective_status = (
                    STATUS_CLEAR
                )
            else:
                effective_status = (
                    STATUS_INVALID
                )

        base.update(
            {
                "observed_estop_status":
                    observed_status,
                "observed_estop_status_name":
                    STATUS_NAMES[
                        observed_status
                    ],

                "estop_status":
                    effective_status,
                "estop_status_name":
                    STATUS_NAMES[
                        effective_status
                    ],

                "passes_estop_gate":
                    effective_status
                    == STATUS_CLEAR,

                "invalid_reasons":
                    observed[
                        "invalid_reasons"
                    ],

                "hardware_fault_reasons":
                    observed[
                        "hardware_fault_reasons"
                    ],

                "qualification_reasons":
                    qualification_reasons,

                "production_qualification_complete":
                    production_qualification_complete,

                "simulation_qualification_complete":
                    simulation_qualification_complete,

                "safety_profile":
                    self._safety_profile,
            }
        )

        # If observed CLEAR was demoted to INVALID solely because
        # production qualification is incomplete, make that visible
        # in the authoritative invalid-reason list as well.
        if (
            observed_status == STATUS_CLEAR
            and effective_status
            == STATUS_INVALID
        ):
            base["invalid_reasons"] = sorted(
                set(
                    list(
                        base[
                            "invalid_reasons"
                        ]
                    )
                    + [
                        "PRODUCTION_CLEAR_"
                        "QUALIFICATION_FAILED"
                    ]
                )
            )

        return base

    # ------------------------------------------------------------------
    # Diagnostics
    # ------------------------------------------------------------------

    @staticmethod
    def _diagnostic_level(
        status: int,
    ) -> int:
        if status == STATUS_CLEAR:
            return DiagnosticStatus.OK

        if status == STATUS_RESET_REQUIRED:
            return DiagnosticStatus.WARN

        if status == STATUS_UNKNOWN:
            return DiagnosticStatus.STALE

        return DiagnosticStatus.ERROR

    @staticmethod
    def _key_value(
        key: str,
        value: Any,
    ) -> KeyValue:
        item = KeyValue()
        item.key = key

        if isinstance(value, (dict, list)):
            item.value = json.dumps(
                value,
                separators=(",", ":"),
                sort_keys=True,
            )
        elif isinstance(value, bool):
            item.value = (
                "true" if value else "false"
            )
        elif value is None:
            item.value = "null"
        else:
            item.value = str(value)

        return item

    def _publish_diagnostics(
        self,
        payload: dict[str, Any],
    ) -> None:
        status = DiagnosticStatus()

        status.level = (
            self._diagnostic_level(
                int(
                    payload[
                        "estop_status"
                    ]
                )
            )
        )

        status.name = (
            "humanoid_safety/"
            "estop_supervisor"
        )

        status.hardware_id = (
            "asimov_v1_estop_system"
        )

        status.message = str(
            payload["estop_status_name"]
        )

        keys = (
            "estop_status",
            "estop_status_name",
            "observed_estop_status",
            "observed_estop_status_name",
            "passes_estop_gate",
            "contract_valid",
            "input_received",
            "input_age_sec",
            "source",
            "source_class",
            "source_sequence",
            "invalid_reasons",
            "hardware_fault_reasons",
            "qualification_reasons",
            "production_qualification_complete",
            "passive_observer",
            "command_output_created",
            "controller_activation_requested",
            "physical_estop_reset_requested",
            "contactor_close_requested",
            "actuator_power_enable_requested",
            "automatic_rearm_requested",
        )

        status.values = [
            self._key_value(
                key,
                payload.get(key),
            )
            for key in keys
        ]

        message = DiagnosticArray()
        message.header.stamp = (
            self.get_clock().now().to_msg()
        )
        message.status = [status]

        self._diagnostics_publisher.publish(
            message
        )

    # ------------------------------------------------------------------
    # Periodic output
    # ------------------------------------------------------------------

    def _on_timer(self) -> None:
        payload = self._build_payload()

        message = String()
        message.data = json.dumps(
            payload,
            separators=(",", ":"),
            sort_keys=True,
            allow_nan=False,
        )

        self._status_publisher.publish(
            message
        )

        self._publish_diagnostics(
            payload
        )


def main(args=None) -> None:
    rclpy.init(args=args)

    node = EstopSupervisorNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
