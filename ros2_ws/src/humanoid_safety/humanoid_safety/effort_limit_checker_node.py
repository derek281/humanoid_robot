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


STATUS_UNKNOWN = 0
STATUS_OK = 1
STATUS_WARNING = 2
STATUS_VIOLATION = 3
STATUS_INVALID = 4

STATUS_NAMES = {
    STATUS_UNKNOWN: "UNKNOWN",
    STATUS_OK: "OK",
    STATUS_WARNING: "WARNING",
    STATUS_VIOLATION: "VIOLATION",
    STATUS_INVALID: "INVALID",
}


class EffortLimitCheckerNode(Node):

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
            self._contract_path = (
                Path(
                    get_package_share_directory(
                        "humanoid_safety"
                    )
                )
                / "config"
                / "asimov_v1_effort_limit_contract.yaml"
            )

        self._contract: dict[str, Any] = {}
        self._contract_valid = False
        self._contract_errors: list[str] = []

        self._canonical_names: list[str] = []
        self._joint_contracts: dict[
            str,
            dict[str, Any],
        ] = {}

        self._state_timeout_sec = 0.15

        self._hardware_specification_complete = False
        self._hardware_torque_limits_validated = False
        self._backend_semantics_approved = False
        self._peak_duration_validated = False
        self._production_enforcement_enabled = False

        self._latest_state: HumanoidState | None = None
        self._latest_receipt_steady_ns: int | None = None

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
                f"{len(self._canonical_names)} joints."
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
        self._latest_state = message

        self._latest_receipt_steady_ns = (
            self._steady_clock.now().nanoseconds
        )

        self._state_message_count += 1

    def _receipt_age_sec(
        self,
    ) -> float | None:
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

        # If the incoming state is malformed or stale, report it as invalid
        # before attempting any per-joint effort classification.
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

        # Compare each observed effort against the rated and peak torque limits
        # from the contract and classify the joint as OK, warning, or violation.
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
        reasons: list[str] = []

        if not self._hardware_specification_complete:
            reasons.append(
                "HARDWARE_SPECIFICATION_INCOMPLETE"
            )

        if not self._hardware_torque_limits_validated:
            reasons.append(
                "HARDWARE_TORQUE_LIMITS_UNVALIDATED"
            )

        if not self._backend_semantics_approved:
            reasons.append(
                "BACKEND_SEMANTICS_UNAPPROVED"
            )

        if not self._production_enforcement_enabled:
            reasons.append(
                "PRODUCTION_ENFORCEMENT_DISABLED"
            )

        return reasons

    def _build_payload(
        self,
    ) -> dict[str, Any]:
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

        # These fields are exposed in diagnostics to make the safety outcome
        # inspectable without decoding the full JSON status payload.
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
            "backend_semantics_approved",
            "hardware_torque_limits_validated",
            "production_enforcement_enabled",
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
        # Build a fresh safety payload on each timer tick and publish it to the
        # status topic and diagnostics topic.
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
