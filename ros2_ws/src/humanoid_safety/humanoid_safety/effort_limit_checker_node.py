#!/usr/bin/env python3
"""Passive safety node that evaluates observed joint effort against a contract."""

import json
import math
from pathlib import Path
from typing import Any

import rclpy
import yaml

from ament_index_python.packages import (
    get_package_share_directory,
)
from diagnostic_msgs.msg import (
    DiagnosticArray,
    DiagnosticStatus,
    KeyValue,
)
from humanoid_control_msgs.msg import HumanoidState
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import String


# Status codes for effort limit evaluation outcomes
STATUS_UNKNOWN = 0      # No state received or qualification incomplete
STATUS_OK = 1           # All joints within rated torque limits
STATUS_WARNING = 2      # One or more joints at or above rated torque
STATUS_VIOLATION = 3    # One or more joints exceeding peak torque limit
STATUS_INVALID = 4      # Contract or state is malformed/stale

# Mapping of status codes to human-readable names
STATUS_NAMES = {
    STATUS_UNKNOWN: "UNKNOWN",
    STATUS_OK: "OK",
    STATUS_WARNING: "WARNING",
    STATUS_VIOLATION: "VIOLATION",
    STATUS_INVALID: "INVALID",
}


class EffortLimitCheckerNode(Node):
    """Passive safety observer node that validates observed joint efforts against a contract.
    
    This node loads an effort limit contract from a YAML file, subscribes to synchronized
    HumanoidState messages, and publishes safety status based on whether observed joint
    efforts fall within rated and peak torque limits. The node operates in passive mode
    only (no command output or controller activation).
    """

    def __init__(self) -> None:
        super().__init__("effort_limit_checker_node")

        self.declare_parameter(
            "synchronized_state_topic",
            "/humanoid/state/synchronized",
        )
        self.declare_parameter(
            "status_topic",
            "/humanoid/safety/effort_limit_status",
        )
        self.declare_parameter(
            "diagnostics_topic",
            "/diagnostics",
        )
        self.declare_parameter(
            "contract_path",
            "",
        )
        self.declare_parameter(
            "safety_profile",
            "production",
        )
        self.declare_parameter(
            "publish_period_sec",
            0.05,
        )

        self._state_topic = str(
            self.get_parameter(
                "synchronized_state_topic"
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

        self._publish_period_sec = float(
            self.get_parameter(
                "publish_period_sec"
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

        requested_contract_path = str(
            self.get_parameter(
                "contract_path"
            ).value
        ).strip()

        if requested_contract_path:
            self._contract_path = Path(
                requested_contract_path
            )
        else:
            contract_filename = (
                "asimov_v1_effort_limit_contract_simulation.yaml"
                if self._safety_profile == "simulation"
                else "asimov_v1_effort_limit_contract.yaml"
            )

            self._contract_path = (
                Path(
                    get_package_share_directory(
                        "humanoid_safety"
                    )
                )
                / "config"
                / contract_filename
            )

        self._contract: dict[str, Any] = {}
        self._contract_valid = False
        self._contract_errors: list[str] = []

        self._canonical_names: list[str] = []
        self._joint_contracts: dict[
            str,
            dict[str, Any],
        ] = {}

        # Maximum age (in seconds) of the received state before it's considered stale
        self._state_timeout_sec = 0.15

        # Contract qualification flags - indicate whether the contract has been validated
        # and approved for the current safety profile (production or simulation)
        self._hardware_specification_complete = False
        self._hardware_torque_limits_validated = False
        self._backend_semantics_approved = False
        self._peak_duration_validated = False
        self._production_enforcement_enabled = False
        self._simulation_backend_semantics_approved = False
        self._simulation_enforcement_enabled = False

        # Latest received state message and timestamp for timeout detection
        self._latest_state: HumanoidState | None = None
        self._latest_receipt_steady_ns: int | None = None

        # Message counters for tracking and debugging
        self._state_message_count = 0
        self._output_sequence = 0

        self._steady_clock = Clock(
            clock_type=ClockType.STEADY_TIME
        )

        # Load and validate the contract before the node starts evaluating state.
        self._load_contract()

        self._status_pub = self.create_publisher(
            String,
            self._status_topic,
            10,
        )

        self._diagnostics_pub = self.create_publisher(
            DiagnosticArray,
            self._diagnostics_topic,
            10,
        )

        self._state_sub = self.create_subscription(
            HumanoidState,
            self._state_topic,
            self._state_callback,
            qos_profile_sensor_data,
        )

        self._timer = self.create_timer(
            self._publish_period_sec,
            self._timer_callback,
            clock=self._steady_clock,
        )

        if self._contract_valid:
            self.get_logger().info(
                "Loaded ASIMOV v1 effort contract for "
                f"{len(self._canonical_names)} joints; "
                f"safety_profile={self._safety_profile}; "
                f"contract={self._contract_path}."
            )
        else:
            self.get_logger().error(
                "Effort contract is invalid: "
                + ",".join(self._contract_errors)
            )

        self.get_logger().warning(
            "Passive observer only: no command output "
            "and no controller activation."
        )

    def _load_contract(self) -> None:
        """Load and validate the effort limit contract from the configured YAML file.
        
        Performs comprehensive validation of:
        - Contract structure and schema version
        - Robot ID and effort units
        - Joint count and uniqueness
        - Rated and peak torque values
        - Qualification flags for the current safety profile
        """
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
                "CONTRACT_PARSE_ERROR:"
                f"{type(exc).__name__}"
            ]
            return

        if not isinstance(loaded, dict):
            self._contract_errors = [
                "CONTRACT_ROOT_NOT_MAPPING"
            ]
            return

        self._contract = loaded

        # Verify that the contract is for the expected robot and uses the
        # expected effort units before any joint-level checks are performed.
        if loaded.get("schema_version") != 2:
            errors.append(
                "UNSUPPORTED_CONTRACT_SCHEMA"
            )

        if loaded.get("robot_id") != "asimov_v1":
            errors.append(
                "WRONG_ROBOT_ID"
            )

        if loaded.get("units") != "N*m":
            errors.append(
                "WRONG_EFFORT_UNITS"
            )

        source = loaded.get("source")

        if not isinstance(source, dict):
            errors.append(
                "SOURCE_SECTION_MISSING"
            )
            source = {}

        canonical_count = source.get(
            "canonical_joint_count"
        )

        if canonical_count != 25:
            errors.append(
                "CANONICAL_JOINT_COUNT_NOT_25"
            )

        policy = loaded.get("policy")

        if not isinstance(policy, dict):
            errors.append(
                "POLICY_SECTION_MISSING"
            )
            policy = {}

        try:
            self._state_timeout_sec = float(
                policy.get(
                    "state_timeout_sec",
                    0.15,
                )
            )
        except (TypeError, ValueError):
            errors.append(
                "INVALID_STATE_TIMEOUT"
            )

        if (
            not math.isfinite(
                self._state_timeout_sec
            )
            or self._state_timeout_sec <= 0.0
        ):
            errors.append(
                "INVALID_STATE_TIMEOUT"
            )

        if (
            policy.get("authorization_policy")
            != "ONLY_OK_PASSES"
        ):
            errors.append(
                "AUTHORIZATION_POLICY_NOT_FAIL_CLOSED"
            )

        qualification = loaded.get(
            "qualification"
        )

        if not isinstance(
            qualification,
            dict,
        ):
            errors.append(
                "QUALIFICATION_SECTION_MISSING"
            )
            qualification = {}

        self._hardware_specification_complete = bool(
            qualification.get(
                "hardware_specification_complete",
                False,
            )
        )

        self._hardware_torque_limits_validated = bool(
            qualification.get(
                "hardware_torque_limits_validated",
                False,
            )
        )

        self._backend_semantics_approved = bool(
            qualification.get(
                "backend_semantics_approved",
                False,
            )
        )

        self._peak_duration_validated = bool(
            qualification.get(
                "peak_duration_validated",
                False,
            )
        )

        self._simulation_backend_semantics_approved = bool(
            qualification.get(
                "simulation_backend_semantics_approved",
                False,
            )
        )

        self._simulation_enforcement_enabled = bool(
            qualification.get(
                "simulation_enforcement_enabled",
                False,
            )
        )

        self._production_enforcement_enabled = bool(
            qualification.get(
                "production_enforcement_enabled",
                False,
            )
        )

        joints = loaded.get("joints")

        if not isinstance(joints, list):
            errors.append(
                "JOINTS_NOT_LIST"
            )
            joints = []

        if len(joints) != 25:
            errors.append(
                "JOINT_CONTRACT_COUNT_NOT_25"
            )

        names: list[str] = []
        joint_contracts: dict[
            str,
            dict[str, Any],
        ] = {}

        # Validate each joint entry and collect the canonical joint names.
        # Ensures all required fields are present and valid (name, torque limits, hardware flag)
        for index, entry in enumerate(joints):
            if not isinstance(entry, dict):
                errors.append(
                    f"JOINT_ENTRY_{index}_NOT_MAPPING"
                )
                continue

            name = entry.get("name")

            if (
                not isinstance(name, str)
                or not name
            ):
                errors.append(
                    f"JOINT_ENTRY_{index}_NAME_INVALID"
                )
                continue

            if name in joint_contracts:
                errors.append(
                    f"DUPLICATE_JOINT:{name}"
                )
                continue

            if (
                entry.get(
                    "real_hardware_actuated"
                )
                is not True
            ):
                errors.append(
                    f"REAL_ACTUATOR_NOT_TRUE:{name}"
                )

            rated = entry.get(
                "rated_torque_nm"
            )
            peak = entry.get(
                "peak_torque_nm"
            )

            if not isinstance(
                rated,
                (int, float),
            ):
                errors.append(
                    f"RATED_TORQUE_INVALID:{name}"
                )
                continue

            if not isinstance(
                peak,
                (int, float),
            ):
                errors.append(
                    f"PEAK_TORQUE_INVALID:{name}"
                )
                continue

            rated = float(rated)
            peak = float(peak)

            if (
                not math.isfinite(rated)
                or rated <= 0.0
            ):
                errors.append(
                    f"RATED_TORQUE_INVALID:{name}"
                )

            if (
                not math.isfinite(peak)
                or peak < rated
            ):
                errors.append(
                    f"PEAK_TORQUE_INVALID:{name}"
                )

            names.append(name)
            joint_contracts[name] = entry

        if len(set(names)) != 25:
            errors.append(
                "CANONICAL_NAMES_NOT_UNIQUE_25"
            )

        self._canonical_names = names
        self._joint_contracts = joint_contracts
        self._contract_errors = sorted(
            set(errors)
        )
        self._contract_valid = not self._contract_errors

    def _state_callback(
        self,
        message: HumanoidState,
    ) -> None:
        """ROS2 subscription callback for synchronized HumanoidState messages.
        
        Stores the latest state message and records the receipt timestamp for
        timeout detection during the evaluation phase.
        """
        self._latest_state = message

        self._latest_receipt_steady_ns = (
            self._steady_clock.now().nanoseconds
        )

        self._state_message_count += 1

    def _receipt_age_sec(
        self,
    ) -> float | None:
        """Calculate the age of the most recently received state message in seconds.
        
        Returns None if no state has been received yet.
        """
        if self._latest_receipt_steady_ns is None:
            return None

        now_ns = (
            self._steady_clock.now().nanoseconds
        )

        return max(
            0.0,
            (
                now_ns
                - self._latest_receipt_steady_ns
            )
            / 1.0e9,
        )

    def _evaluate_observed_effort(
        self,
        state: HumanoidState,
    ) -> dict[str, Any]:
        """Evaluate observed joint efforts against the loaded contract limits.
        
        First validates the state message structure (joint count, names, data validity).
        Then compares each joint's absolute effort against rated (warning) and peak
        (violation) torque limits to classify the system status.
        
        Returns a dictionary with status, invalid reasons (if any), and per-joint results.
        """
        invalid_reasons: list[str] = []

        incoming_names = list(
            state.joint_names
        )

        if len(incoming_names) != 25:
            invalid_reasons.append(
                "JOINT_NAME_COUNT_NOT_25"
            )

        if len(set(incoming_names)) != len(
            incoming_names
        ):
            invalid_reasons.append(
                "DUPLICATE_JOINT_NAMES"
            )

        incoming_set = set(incoming_names)
        expected_set = set(
            self._canonical_names
        )

        missing = sorted(
            expected_set - incoming_set
        )
        unexpected = sorted(
            incoming_set - expected_set
        )

        if missing:
            invalid_reasons.append(
                "MISSING_CANONICAL_JOINTS"
            )

        if unexpected:
            invalid_reasons.append(
                "UNEXPECTED_JOINTS"
            )

        order_matches = (
            incoming_names
            == self._canonical_names
        )

        reordered_by_name = (
            not order_matches
            and not missing
            and not unexpected
            and len(incoming_names) == 25
            and len(set(incoming_names)) == 25
        )

        if not bool(
            state.joint_state_valid
        ):
            invalid_reasons.append(
                "JOINT_STATE_INVALID"
            )

        if not bool(
            state.effort_valid
        ):
            invalid_reasons.append(
                "EFFORT_INVALID"
            )

        if not bool(
            state.synchronized
        ):
            invalid_reasons.append(
                "STATE_NOT_SYNCHRONIZED"
            )

        joint_age_sec = float(
            state.joint_age_sec
        )

        if not math.isfinite(
            joint_age_sec
        ):
            invalid_reasons.append(
                "JOINT_AGE_NONFINITE"
            )
        elif (
            joint_age_sec
            > self._state_timeout_sec
        ):
            invalid_reasons.append(
                "JOINT_STATE_STALE"
            )

        receipt_age_sec = (
            self._receipt_age_sec()
        )

        if receipt_age_sec is None:
            invalid_reasons.append(
                "RECEIPT_TIME_MISSING"
            )
        elif (
            receipt_age_sec
            > self._state_timeout_sec
        ):
            invalid_reasons.append(
                "STATE_TIMEOUT"
            )

        effort_values = list(
            state.effort
        )

        if len(effort_values) != 25:
            invalid_reasons.append(
                "EFFORT_COUNT_NOT_25"
            )

        if any(
            not math.isfinite(float(value))
            for value in effort_values
        ):
            invalid_reasons.append(
                "EFFORT_NONFINITE"
            )

        # If the incoming state is malformed, stale, or contains invalid data,
        # report it as STATUS_INVALID immediately without attempting per-joint evaluation.
        if invalid_reasons:
            return {
                "status": STATUS_INVALID,
                "status_name":
                    STATUS_NAMES[STATUS_INVALID],
                "invalid_reasons":
                    sorted(set(invalid_reasons)),
                "warning_joints": [],
                "violation_joints": [],
                "ok_joint_count": 0,
                "warning_joint_count": 0,
                "violation_joint_count": 0,
                "worst_joint": None,
                "worst_rated_ratio": None,
                "joint_order_matches_contract":
                    order_matches,
                "joint_order_reordered_by_name":
                    reordered_by_name,
            }

        index_by_name = {
            name: index
            for index, name
            in enumerate(incoming_names)
        }

        warning_joints: list[str] = []
        violation_joints: list[str] = []

        ok_joint_count = 0

        worst_joint: str | None = None
        worst_rated_ratio = -1.0

        # Iterate through each joint in canonical order, comparing observed effort
        # against contract limits:
        # - effort < rated: STATUS_OK
        # - rated <= effort <= peak: STATUS_WARNING
        # - effort > peak: STATUS_VIOLATION
        for name in self._canonical_names:
            index = index_by_name[name]

            effort = abs(
                float(
                    effort_values[index]
                )
            )

            contract = (
                self._joint_contracts[name]
            )

            rated = float(
                contract["rated_torque_nm"]
            )

            peak = float(
                contract["peak_torque_nm"]
            )

            rated_ratio = (
                effort / rated
            )

            if rated_ratio > worst_rated_ratio:
                worst_rated_ratio = (
                    rated_ratio
                )
                worst_joint = name

            if effort > peak:
                violation_joints.append(
                    name
                )
            elif effort >= rated:
                warning_joints.append(
                    name
                )
            else:
                ok_joint_count += 1

        if violation_joints:
            status = STATUS_VIOLATION
        elif warning_joints:
            status = STATUS_WARNING
        else:
            status = STATUS_OK

        return {
            "status": status,
            "status_name":
                STATUS_NAMES[status],
            "invalid_reasons": [],
            "warning_joints":
                warning_joints,
            "violation_joints":
                violation_joints,
            "ok_joint_count":
                ok_joint_count,
            "warning_joint_count":
                len(warning_joints),
            "violation_joint_count":
                len(violation_joints),
            "worst_joint":
                worst_joint,
            "worst_rated_ratio":
                (
                    worst_rated_ratio
                    if worst_joint is not None
                    else None
                ),
            "joint_order_matches_contract":
                order_matches,
            "joint_order_reordered_by_name":
                reordered_by_name,
        }

    def _qualification_reasons(
        self,
    ) -> list[str]:
        """Check contract qualification status for the current safety profile.
        
        Returns a list of reasons why the contract is not fully qualified. An empty
        list means the contract is ready for enforcement.
        """
        reasons: list[str] = []

        if not self._hardware_specification_complete:
            reasons.append(
                "HARDWARE_SPECIFICATION_INCOMPLETE"
            )

        if not self._hardware_torque_limits_validated:
            reasons.append(
                "HARDWARE_TORQUE_LIMITS_UNVALIDATED"
            )

        if self._safety_profile == "simulation":
            if not self._simulation_backend_semantics_approved:
                reasons.append(
                    "SIMULATION_BACKEND_SEMANTICS_UNAPPROVED"
                )

            if not self._simulation_enforcement_enabled:
                reasons.append(
                    "SIMULATION_ENFORCEMENT_DISABLED"
                )

            # Safety invariant: A simulation-qualified contract must never silently
            # become production-qualified. Production enforcement requires explicit
            # hardware-level qualification and cannot be inherited from simulation.
            if self._production_enforcement_enabled:
                reasons.append(
                    "SIMULATION_FALSELY_PRODUCTION_ENFORCEMENT_ENABLED"
                )

        else:
            if not self._backend_semantics_approved:
                reasons.append(
                    "BACKEND_SEMANTICS_UNAPPROVED"
                )

            if not self._production_enforcement_enabled:
                reasons.append(
                    "PRODUCTION_ENFORCEMENT_DISABLED"
                )

        return reasons

    def _simulation_qualification_complete(
        self,
    ) -> bool:
        return (
            self._safety_profile == "simulation"
            and self._hardware_specification_complete
            and self._hardware_torque_limits_validated
            and self._simulation_backend_semantics_approved
            and self._simulation_enforcement_enabled
            and not self._production_enforcement_enabled
        )

    def _build_payload(
        self,
    ) -> dict[str, Any]:
        """Build a comprehensive safety status payload for publication.
        
        Constructs a JSON-serializable dictionary containing:
        - Contract information and validation status
        - Node configuration parameters
        - Latest observed state and effort evaluation results
        - Qualification flags for the safety profile
        - Worst-case joint effort ratio
        
        Returns STATUS_INVALID if contract is invalid, STATUS_UNKNOWN if no state
        has been received, otherwise returns the observed effort status.
        """
        # Increment the output counter so each published payload is traceable.
        self._output_sequence += 1

        receipt_age_sec = (
            self._receipt_age_sec()
        )

        base: dict[str, Any] = {
            "schema_version": 1,
            "node":
                "/effort_limit_checker_node",
            "contract_path":
                str(self._contract_path),
            "contract_schema_version":
                self._contract.get(
                    "schema_version"
                ),
            "contract_valid":
                self._contract_valid,
            "contract_errors":
                list(self._contract_errors),
            "state_topic":
                self._state_topic,
            "status_topic":
                self._status_topic,
            "state_timeout_sec":
                self._state_timeout_sec,
            "state_received":
                self._latest_state is not None,
            "state_message_count":
                self._state_message_count,
            "state_receipt_age_sec":
                receipt_age_sec,
            "output_sequence":
                self._output_sequence,
            "safety_profile":
                self._safety_profile,
            "hardware_specification_complete":
                self._hardware_specification_complete,
            "hardware_torque_limits_validated":
                self._hardware_torque_limits_validated,
            "backend_semantics_approved":
                self._backend_semantics_approved,
            "peak_duration_validated":
                self._peak_duration_validated,
            "production_enforcement_enabled":
                self._production_enforcement_enabled,
            "simulation_backend_semantics_approved":
                self._simulation_backend_semantics_approved,
            "simulation_enforcement_enabled":
                self._simulation_enforcement_enabled,
            "simulation_qualification_complete":
                self._simulation_qualification_complete(),
            "authorization_policy":
                "ONLY_OK_PASSES",
            "passive_observer":
                True,
            "command_output_created":
                False,
            "controller_activation_requested":
                False,
        }

        if not self._contract_valid:
            base.update(
                {
                    "limit_status":
                        STATUS_INVALID,
                    "limit_status_name":
                        "INVALID",
                    "observed_limit_status":
                        STATUS_INVALID,
                    "observed_limit_status_name":
                        "INVALID",
                    "invalid_reasons":
                        list(
                            self._contract_errors
                        ),
                    "qualification_reasons":
                        [],
                    "warning_joint_count": 0,
                    "violation_joint_count": 0,
                    "warning_joints": [],
                    "violation_joints": [],
                    "worst_joint": None,
                    "worst_rated_ratio": None,
                }
            )
            return base

        if self._latest_state is None:
            base.update(
                {
                    "limit_status":
                        STATUS_UNKNOWN,
                    "limit_status_name":
                        "UNKNOWN",
                    "observed_limit_status":
                        STATUS_UNKNOWN,
                    "observed_limit_status_name":
                        "UNKNOWN",
                    "invalid_reasons":
                        ["NO_STATE_MESSAGE"],
                    "qualification_reasons":
                        self._qualification_reasons(),
                    "warning_joint_count": 0,
                    "violation_joint_count": 0,
                    "warning_joints": [],
                    "violation_joints": [],
                    "worst_joint": None,
                    "worst_rated_ratio": None,
                }
            )
            return base

        observed = (
            self._evaluate_observed_effort(
                self._latest_state
            )
        )

        qualification_reasons = (
            self._qualification_reasons()
        )

        authoritative_status = int(
            observed["status"]
        )

        authoritative_reasons = list(
            observed["invalid_reasons"]
        )

        if (
            authoritative_status
            != STATUS_INVALID
            and qualification_reasons
        ):
            authoritative_status = (
                STATUS_INVALID
            )
            authoritative_reasons.extend(
                qualification_reasons
            )

        base.update(
            {
                "source_sequence":
                    int(
                        self._latest_state.sequence
                    ),
                "joint_state_valid":
                    bool(
                        self._latest_state
                        .joint_state_valid
                    ),
                "effort_valid":
                    bool(
                        self._latest_state
                        .effort_valid
                    ),
                "state_synchronized":
                    bool(
                        self._latest_state
                        .synchronized
                    ),
                "joint_age_sec":
                    float(
                        self._latest_state
                        .joint_age_sec
                    ),
                "limit_status":
                    authoritative_status,
                "limit_status_name":
                    STATUS_NAMES[
                        authoritative_status
                    ],
                "observed_limit_status":
                    int(
                        observed["status"]
                    ),
                "observed_limit_status_name":
                    str(
                        observed["status_name"]
                    ),
                "invalid_reasons":
                    sorted(
                        set(
                            authoritative_reasons
                        )
                    ),
                "qualification_reasons":
                    qualification_reasons,
                "ok_joint_count":
                    int(
                        observed[
                            "ok_joint_count"
                        ]
                    ),
                "warning_joint_count":
                    int(
                        observed[
                            "warning_joint_count"
                        ]
                    ),
                "violation_joint_count":
                    int(
                        observed[
                            "violation_joint_count"
                        ]
                    ),
                "warning_joints":
                    observed[
                        "warning_joints"
                    ],
                "violation_joints":
                    observed[
                        "violation_joints"
                    ],
                "worst_joint":
                    observed[
                        "worst_joint"
                    ],
                "worst_rated_ratio":
                    observed[
                        "worst_rated_ratio"
                    ],
                "joint_order_matches_contract":
                    observed[
                        "joint_order_matches_contract"
                    ],
                "joint_order_reordered_by_name":
                    observed[
                        "joint_order_reordered_by_name"
                    ],
            }
        )

        return base

    @staticmethod
    def _diagnostic_level(
        status: int,
    ) -> int:
        """Map effort limit status code to ROS2 diagnostic level.
        
        Translates internal status codes to DiagnosticStatus levels for integration
        with the standard ROS2 diagnostics aggregator.
        """
        if status == STATUS_OK:
            return DiagnosticStatus.OK

        if status == STATUS_WARNING:
            return DiagnosticStatus.WARN

        if status == STATUS_UNKNOWN:
            return DiagnosticStatus.STALE

        return DiagnosticStatus.ERROR

    @staticmethod
    def _key_value(
        key: str,
        value: Any,
    ) -> KeyValue:
        """Convert a Python value to a ROS2 KeyValue diagnostic item.
        
        Handles type conversion for booleans, None, collections (as JSON), and scalars.
        """
        item = KeyValue()
        item.key = key

        if isinstance(value, bool):
            item.value = (
                "true"
                if value
                else "false"
            )
        elif value is None:
            item.value = "null"
        elif isinstance(
            value,
            (list, dict),
        ):
            item.value = json.dumps(
                value,
                separators=(",", ":"),
                sort_keys=True,
            )
        else:
            item.value = str(value)

        return item

    def _publish_diagnostics(
        self,
        payload: dict[str, Any],
    ) -> None:
        """Publish a subset of the payload as ROS2 DiagnosticArray.
        
        Extracts key safety fields from the payload and publishes them as structured
        diagnostics for integration with the ROS2 diagnostics aggregator.
        """
        status = DiagnosticStatus()

        status.level = (
            self._diagnostic_level(
                int(
                    payload[
                        "limit_status"
                    ]
                )
            )
        )

        status.name = (
            "humanoid_safety/"
            "effort_limit_checker"
        )

        status.hardware_id = (
            "asimov_v1_joint_effort_contract"
        )

        status.message = str(
            payload[
                "limit_status_name"
            ]
        )

        # Expose these key fields in diagnostics for quick inspection without
        # requiring full JSON payload decoding by external monitoring tools.
        diagnostic_keys = (
            "limit_status",
            "limit_status_name",
            "observed_limit_status",
            "observed_limit_status_name",
            "contract_valid",
            "state_received",
            "joint_state_valid",
            "effort_valid",
            "state_synchronized",
            "warning_joint_count",
            "violation_joint_count",
            "worst_joint",
            "worst_rated_ratio",
            "safety_profile",
            "backend_semantics_approved",
            "hardware_torque_limits_validated",
            "production_enforcement_enabled",
            "simulation_backend_semantics_approved",
            "simulation_enforcement_enabled",
            "simulation_qualification_complete",
            "invalid_reasons",
            "qualification_reasons",
            "command_output_created",
            "controller_activation_requested",
        )

        status.values = [
            self._key_value(
                key,
                payload.get(key),
            )
            for key in diagnostic_keys
        ]

        array = DiagnosticArray()

        array.header.stamp = (
            self.get_clock().now().to_msg()
        )

        array.status = [status]

        self._diagnostics_pub.publish(
            array
        )

    def _timer_callback(
        self,
    ) -> None:
        """Periodic timer callback to build and publish safety status.
        
        On each timer tick, constructs a fresh payload with current safety evaluation
        and publishes it as JSON on the status topic and as structured diagnostics.
        """
        payload = self._build_payload()

        message = String()

        message.data = json.dumps(
            payload,
            separators=(",", ":"),
            sort_keys=True,
            allow_nan=False,
        )

        self._status_pub.publish(
            message
        )

        self._publish_diagnostics(
            payload
        )


def main(args=None) -> None:
    """Main entry point for the effort limit checker node.
    
    Initializes ROS2, creates the node, and enters the spin loop. Handles graceful
    shutdown on keyboard interrupt.
    """
    rclpy.init(args=args)

    node = EffortLimitCheckerNode()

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
