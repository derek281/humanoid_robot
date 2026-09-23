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
from rclpy.executors import ExternalShutdownException
from std_msgs.msg import String


STATUS_UNKNOWN = 0
STATUS_OK = 1
STATUS_WARNING = 2
STATUS_CRITICAL = 3
STATUS_INVALID = 4

STATUS_NAMES = {
    STATUS_UNKNOWN: "UNKNOWN",
    STATUS_OK: "OK",
    STATUS_WARNING: "WARNING",
    STATUS_CRITICAL: "CRITICAL",
    STATUS_INVALID: "INVALID",
}


class ThermalSafetyNode(Node):
    def __init__(self) -> None:
        super().__init__("thermal_safety_node")

        self.declare_parameter(
            "thermal_state_topic",
            "/humanoid/hardware/thermal_state",
        )
        self.declare_parameter(
            "thermal_status_topic",
            "/humanoid/safety/thermal_status",
        )
        self.declare_parameter("diagnostics_topic", "/diagnostics")
        self.declare_parameter("contract_path", "")
        self.declare_parameter("safety_profile", "production")
        self.declare_parameter("state_timeout_sec", 1.0)
        self.declare_parameter("publish_period_sec", 0.10)

        self._thermal_state_topic = str(
            self.get_parameter("thermal_state_topic").value
        )
        self._thermal_status_topic = str(
            self.get_parameter("thermal_status_topic").value
        )
        self._diagnostics_topic = str(
            self.get_parameter("diagnostics_topic").value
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
            raise ValueError("state_timeout_sec must be finite and > 0")

        if (
            not math.isfinite(self._publish_period_sec)
            or self._publish_period_sec <= 0.0
        ):
            raise ValueError("publish_period_sec must be finite and > 0")
        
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

        requested_contract = str(
            self.get_parameter("contract_path").value
        ).strip()

        if requested_contract:
            self._contract_path = Path(
                requested_contract
            )

        else:
            if (
                self._safety_profile
                == "simulation"
            ):
                contract_filename = (
                    "asimov_v1_thermal_limit_"
                    "contract_simulation.yaml"
                )
            else:
                contract_filename = (
                    "asimov_v1_thermal_limit_"
                    "contract.yaml"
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

        self._steady_clock = Clock(clock_type=ClockType.STEADY_TIME)

        self._contract: dict[str, Any] = {}
        self._contract_valid = False
        self._contract_errors: list[str] = []
        self._source_contracts: dict[str, dict[str, Any]] = {}
        self._required_names: set[str] = set()

        self._actuator_temperature_semantics_approved = False
        self._actuator_limits_validated = False
        self._compute_temperature_semantics_approved = False
        self._compute_limits_validated = False
        self._production_enforcement_enabled = False
        self._simulation_enforcement_enabled = False

        self._latest_payload: dict[str, Any] | None = None
        self._latest_receive_steady_ns: int | None = None
        self._input_message_count = 0
        self._parse_error = ""

        self._source_regions: dict[str, int] = {}
        self._output_sequence = 0

        self._load_contract()

        self._status_publisher = self.create_publisher(
            String,
            self._thermal_status_topic,
            10,
        )
        self._diagnostics_publisher = self.create_publisher(
            DiagnosticArray,
            self._diagnostics_topic,
            10,
        )
        self._state_subscription = self.create_subscription(
            String,
            self._thermal_state_topic,
            self._on_thermal_state,
            10,
        )
        self._timer = self.create_timer(
            self._publish_period_sec,
            self._on_timer,
            clock=self._steady_clock,
        )

        if self._contract_valid:
            self.get_logger().info(
                "Loaded ASIMOV v1 thermal contract with "
                f"{len(self._source_contracts)} configured sources."
            )
        else:
            self.get_logger().error(
                "Thermal contract invalid: "
                + ",".join(self._contract_errors)
            )

        self.get_logger().warning(
            "Thermal safety node is passive only. "
            "No command output and no controller activation."
        )

    def _load_contract(self) -> None:
        errors: list[str] = []

        if not self._contract_path.is_file():
            self._contract_errors = ["CONTRACT_FILE_MISSING"]
            return

        try:
            with self._contract_path.open("r", encoding="utf-8") as stream:
                loaded = yaml.safe_load(stream)
        except Exception as exc:
            self._contract_errors = [
                f"CONTRACT_PARSE_ERROR:{type(exc).__name__}"
            ]
            return

        if not isinstance(loaded, dict):
            self._contract_errors = ["CONTRACT_ROOT_NOT_MAPPING"]
            return

        self._contract = loaded

        if loaded.get("schema_version") != 1:
            errors.append("UNSUPPORTED_CONTRACT_SCHEMA")
        if loaded.get("robot_id") != "asimov_v1":
            errors.append("WRONG_ROBOT_ID")
        if loaded.get("units") != "degC":
            errors.append("WRONG_TEMPERATURE_UNITS")

        qualification = loaded.get("qualification")
        if not isinstance(qualification, dict):
            qualification = {}
            errors.append("QUALIFICATION_SECTION_MISSING")

        self._actuator_temperature_semantics_approved = bool(
            qualification.get(
                "actuator_temperature_semantics_approved",
                False,
            )
        )
        self._actuator_limits_validated = bool(
            qualification.get("actuator_limits_validated", False)
        )
        self._compute_temperature_semantics_approved = bool(
            qualification.get(
                "compute_temperature_semantics_approved",
                False,
            )
        )
        self._compute_limits_validated = bool(
            qualification.get("compute_limits_validated", False)
        )
        self._simulation_enforcement_enabled = bool(
            qualification.get(
                "simulation_enforcement_enabled",
                False,
            )
        )

        source_contracts: dict[str, dict[str, Any]] = {}
        required_names: set[str] = set()

        actuators = loaded.get("actuators")
        if not isinstance(actuators, list):
            errors.append("ACTUATORS_NOT_LIST")
            actuators = []
        if len(actuators) != 25:
            errors.append("ACTUATOR_COUNT_NOT_25")

        for entry in actuators:
            self._add_contract_source(
                entry=entry,
                domain="actuator",
                source_contracts=source_contracts,
                required_names=required_names,
                errors=errors,
            )

        computers = loaded.get("computers")
        if not isinstance(computers, list):
            errors.append("COMPUTERS_NOT_LIST")
            computers = []
        if len(computers) != 2:
            errors.append("COMPUTER_COUNT_NOT_2")

        for entry in computers:
            self._add_contract_source(
                entry=entry,
                domain="compute",
                source_contracts=source_contracts,
                required_names=required_names,
                errors=errors,
            )

        if len(source_contracts) != 27:
            errors.append("TOTAL_SOURCE_COUNT_NOT_27")

        self._source_contracts = source_contracts
        self._required_names = required_names
        self._contract_errors = sorted(set(errors))
        self._contract_valid = len(self._contract_errors) == 0

    @staticmethod
    def _add_contract_source(
        *,
        entry: Any,
        domain: str,
        source_contracts: dict[str, dict[str, Any]],
        required_names: set[str],
        errors: list[str],
    ) -> None:
        if not isinstance(entry, dict):
            errors.append(f"{domain.upper()}_ENTRY_INVALID")
            return

        name = entry.get("name")
        if not isinstance(name, str) or not name:
            errors.append(f"{domain.upper()}_NAME_INVALID")
            return

        if name in source_contracts:
            errors.append(f"DUPLICATE_SOURCE:{name}")
            return

        normalized = dict(entry)
        normalized["domain"] = domain
        source_contracts[name] = normalized

        if bool(entry.get("required_for_authorization", False)):
            required_names.add(name)

    def _on_thermal_state(self, message: String) -> None:
        self._input_message_count += 1
        self._latest_receive_steady_ns = self._steady_clock.now().nanoseconds
        self._parse_error = ""

        try:
            payload = json.loads(message.data)
        except (json.JSONDecodeError, TypeError) as exc:
            self._latest_payload = None
            self._parse_error = f"JSON_DECODE_ERROR:{type(exc).__name__}"
            return

        if not isinstance(payload, dict):
            self._latest_payload = None
            self._parse_error = "PAYLOAD_NOT_OBJECT"
            return

        self._latest_payload = payload

    def _receipt_age_sec(self) -> float | None:
        if self._latest_receive_steady_ns is None:
            return None

        now_ns = self._steady_clock.now().nanoseconds
        return max(
            0.0,
            (now_ns - self._latest_receive_steady_ns) / 1.0e9,
        )

    @staticmethod
    def _limits_available(contract: dict[str, Any]) -> bool:
        warning = contract.get("warning_temperature_c")
        critical = contract.get("critical_temperature_c")
        hysteresis = contract.get("hysteresis_c")
        values = (warning, critical, hysteresis)

        if any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            for value in values
        ):
            return False

        warning = float(warning)
        critical = float(critical)
        hysteresis = float(hysteresis)

        return (
            math.isfinite(warning)
            and math.isfinite(critical)
            and math.isfinite(hysteresis)
            and critical > warning
            and hysteresis > 0.0
        )

    def _classify_with_hysteresis(
        self,
        name: str,
        temperature_c: float,
        contract: dict[str, Any],
    ) -> int:
        warning = float(contract["warning_temperature_c"])
        critical = float(contract["critical_temperature_c"])
        hysteresis = float(contract["hysteresis_c"])
        previous = self._source_regions.get(name, STATUS_OK)

        if previous == STATUS_CRITICAL:
            if temperature_c >= critical - hysteresis:
                state = STATUS_CRITICAL
            elif temperature_c >= warning:
                state = STATUS_WARNING
            else:
                state = STATUS_OK
        elif previous == STATUS_WARNING:
            if temperature_c >= critical:
                state = STATUS_CRITICAL
            elif temperature_c >= warning - hysteresis:
                state = STATUS_WARNING
            else:
                state = STATUS_OK
        else:
            if temperature_c >= critical:
                state = STATUS_CRITICAL
            elif temperature_c >= warning:
                state = STATUS_WARNING
            else:
                state = STATUS_OK

        self._source_regions[name] = state
        return state

    def _evaluate_sources(self) -> dict[str, Any]:
        invalid_reasons: list[str] = []
        warning_sources: list[str] = []
        critical_sources: list[str] = []
        invalid_sources: list[str] = []
        source_results: dict[str, dict[str, Any]] = {}

        payload = self._latest_payload
        if not isinstance(payload, dict):
            return {
                "status": STATUS_INVALID,
                "invalid_reasons": ["NO_VALID_PAYLOAD"],
                "warning_sources": [],
                "critical_sources": [],
                "invalid_sources": [],
                "source_results": {},
            }

        if payload.get("schema_version") != 1:
            invalid_reasons.append("INPUT_SCHEMA_INVALID")

        sources = payload.get("sources")
        if not isinstance(sources, list):
            return {
                "status": STATUS_INVALID,
                "invalid_reasons": ["SOURCES_NOT_LIST"],
                "warning_sources": [],
                "critical_sources": [],
                "invalid_sources": [],
                "source_results": {},
            }

        by_name: dict[str, dict[str, Any]] = {}
        for item in sources:
            if not isinstance(item, dict):
                invalid_reasons.append("SOURCE_ENTRY_NOT_OBJECT")
                continue

            name = item.get("name")
            if not isinstance(name, str) or not name:
                invalid_reasons.append("SOURCE_NAME_INVALID")
                continue

            if name in by_name:
                invalid_reasons.append(f"DUPLICATE_SOURCE:{name}")
                continue

            by_name[name] = item

        unexpected = sorted(set(by_name) - set(self._source_contracts))
        if unexpected:
            invalid_reasons.append("UNEXPECTED_SOURCES")

        missing = sorted(self._required_names - set(by_name))
        if missing:
            invalid_reasons.append("REQUIRED_SOURCES_MISSING")
            invalid_sources.extend(missing)

        for name, contract in self._source_contracts.items():
            required = bool(
                contract.get("required_for_authorization", False)
            )
            sample = by_name.get(name)

            if sample is None:
                if required:
                    source_results[name] = {
                        "status": STATUS_INVALID,
                        "status_name": "INVALID",
                        "temperature_c": None,
                        "reasons": ["SOURCE_MISSING"],
                    }
                continue

            reasons: list[str] = []

            if sample.get("domain") != contract["domain"]:
                reasons.append("DOMAIN_MISMATCH")
            if sample.get("source_valid") is not True:
                reasons.append("SOURCE_INVALID")
            if sample.get("communication_ok") is not True:
                reasons.append("COMMUNICATION_INVALID")

            temperature = sample.get("temperature_c")
            temperature_valid = (
                not isinstance(temperature, bool)
                and isinstance(temperature, (int, float))
                and math.isfinite(float(temperature))
            )
            if not temperature_valid:
                reasons.append("TEMPERATURE_NONFINITE_OR_INVALID")

            if not self._limits_available(contract):
                reasons.append("LIMITS_UNAVAILABLE")
            if contract.get("limits_validated") is not True:
                reasons.append("LIMITS_UNVALIDATED")

            if reasons:
                if required:
                    invalid_sources.append(name)
                source_results[name] = {
                    "status": STATUS_INVALID,
                    "status_name": "INVALID",
                    "temperature_c": (
                        float(temperature) if temperature_valid else None
                    ),
                    "reasons": reasons,
                }
                continue

            status = self._classify_with_hysteresis(
                name,
                float(temperature),
                contract,
            )

            if status == STATUS_WARNING:
                warning_sources.append(name)
            elif status == STATUS_CRITICAL:
                critical_sources.append(name)

            source_results[name] = {
                "status": status,
                "status_name": STATUS_NAMES[status],
                "temperature_c": float(temperature),
                "reasons": [],
            }

        if invalid_reasons or invalid_sources:
            status = STATUS_INVALID
        elif critical_sources:
            status = STATUS_CRITICAL
        elif warning_sources:
            status = STATUS_WARNING
        else:
            status = STATUS_OK

        return {
            "status": status,
            "invalid_reasons": sorted(set(invalid_reasons)),
            "warning_sources": sorted(set(warning_sources)),
            "critical_sources": sorted(set(critical_sources)),
            "invalid_sources": sorted(set(invalid_sources)),
            "source_results": source_results,
        }

    def _qualification_reasons(
        self,
    ) -> list[str]:
        reasons: list[str] = []

        if (
            not self.
            _actuator_temperature_semantics_approved
        ):
            reasons.append(
                "ACTUATOR_TEMPERATURE_"
                "SEMANTICS_UNAPPROVED"
            )

        if not self._actuator_limits_validated:
            reasons.append(
                "ACTUATOR_LIMITS_UNVALIDATED"
            )

        if (
            not self.
            _compute_temperature_semantics_approved
        ):
            reasons.append(
                "COMPUTE_TEMPERATURE_"
                "SEMANTICS_UNAPPROVED"
            )

        if not self._compute_limits_validated:
            reasons.append(
                "COMPUTE_LIMITS_UNVALIDATED"
            )

        if self._safety_profile == "simulation":
            if (
                not self.
                _simulation_enforcement_enabled
            ):
                reasons.append(
                    "SIMULATION_ENFORCEMENT_DISABLED"
                )

        else:
            if (
                not self.
                _production_enforcement_enabled
            ):
                reasons.append(
                    "PRODUCTION_ENFORCEMENT_DISABLED"
                )

        return reasons

    def _build_payload(self) -> dict[str, Any]:
        self._output_sequence += 1
        receipt_age = self._receipt_age_sec()

        base: dict[str, Any] = {
            "schema_version": 1,
            "node": self.get_fully_qualified_name(),
            "contract_path": str(self._contract_path),
            "contract_valid": self._contract_valid,
            "contract_errors": list(self._contract_errors),
            "thermal_state_topic": self._thermal_state_topic,
            "thermal_status_topic": self._thermal_status_topic,
            "input_message_count": self._input_message_count,
            "input_received": self._latest_receive_steady_ns is not None,
            "input_age_sec": receipt_age,
            "state_timeout_sec": self._state_timeout_sec,
            "output_sequence": self._output_sequence,
            "expected_source_count": len(self._source_contracts),
            "required_source_count": len(self._required_names),
            "actuator_temperature_semantics_approved":
                self._actuator_temperature_semantics_approved,
            "actuator_limits_validated": self._actuator_limits_validated,
            "compute_temperature_semantics_approved":
                self._compute_temperature_semantics_approved,
            "compute_limits_validated": self._compute_limits_validated,
            "production_enforcement_enabled":
                self._production_enforcement_enabled,
            "authorization_policy": "ONLY_OK_PASSES",
            "passive_observer": True,
            "command_output_created": False,
            "controller_activation_requested": False,
            "warning_source_count": 0,
            "critical_source_count": 0,
            "invalid_source_count": 0,
            "warning_sources": [],
            "critical_sources": [],
            "invalid_sources": [],
            "source_results": {},
            "safety_profile": self._safety_profile,
            "simulation_enforcement_enabled": self._simulation_enforcement_enabled,
            "simulation_qualification_complete":
                (
                    self._safety_profile
                    == "simulation"
                    and not self._qualification_reasons()
                ),
        }

        if not self._contract_valid:
            base.update(
                {
                    "thermal_status": STATUS_INVALID,
                    "thermal_status_name": "INVALID",
                    "observed_thermal_status": STATUS_INVALID,
                    "observed_thermal_status_name": "INVALID",
                    "invalid_reasons": list(self._contract_errors),
                    "qualification_reasons": [],
                }
            )
            return base

        if self._latest_receive_steady_ns is None:
            base.update(
                {
                    "thermal_status": STATUS_UNKNOWN,
                    "thermal_status_name": "UNKNOWN",
                    "observed_thermal_status": STATUS_UNKNOWN,
                    "observed_thermal_status_name": "UNKNOWN",
                    "invalid_reasons": ["NO_THERMAL_STATE_MESSAGE"],
                    "qualification_reasons": self._qualification_reasons(),
                }
            )
            return base

        if receipt_age is None or receipt_age > self._state_timeout_sec:
            base.update(
                {
                    "thermal_status": STATUS_INVALID,
                    "thermal_status_name": "INVALID",
                    "observed_thermal_status": STATUS_INVALID,
                    "observed_thermal_status_name": "INVALID",
                    "invalid_reasons": ["THERMAL_STATE_STALE"],
                    "qualification_reasons": self._qualification_reasons(),
                }
            )
            return base

        if self._parse_error:
            base.update(
                {
                    "thermal_status": STATUS_INVALID,
                    "thermal_status_name": "INVALID",
                    "observed_thermal_status": STATUS_INVALID,
                    "observed_thermal_status_name": "INVALID",
                    "invalid_reasons": [self._parse_error],
                    "qualification_reasons": self._qualification_reasons(),
                }
            )
            return base

        observed = self._evaluate_sources()
        observed_status = int(observed["status"])
        qualification_reasons = self._qualification_reasons()

        authoritative_status = observed_status
        authoritative_invalid_reasons = list(observed["invalid_reasons"])

        if authoritative_status != STATUS_INVALID and qualification_reasons:
            authoritative_status = STATUS_INVALID
            authoritative_invalid_reasons.extend(qualification_reasons)

        base.update(
            {
                "thermal_status": authoritative_status,
                "thermal_status_name": STATUS_NAMES[authoritative_status],
                "observed_thermal_status": observed_status,
                "observed_thermal_status_name": STATUS_NAMES[observed_status],
                "invalid_reasons": sorted(
                    set(authoritative_invalid_reasons)
                ),
                "qualification_reasons": qualification_reasons,
                "warning_sources": observed["warning_sources"],
                "critical_sources": observed["critical_sources"],
                "invalid_sources": observed["invalid_sources"],
                "warning_source_count": len(observed["warning_sources"]),
                "critical_source_count": len(observed["critical_sources"]),
                "invalid_source_count": len(observed["invalid_sources"]),
                "source_results": observed["source_results"],
            }
        )
        return base

    @staticmethod
    def _diagnostic_level(status: int) -> int:
        if status == STATUS_OK:
            return DiagnosticStatus.OK
        if status == STATUS_WARNING:
            return DiagnosticStatus.WARN
        if status == STATUS_UNKNOWN:
            return DiagnosticStatus.STALE
        return DiagnosticStatus.ERROR

    @staticmethod
    def _key_value(key: str, value: Any) -> KeyValue:
        item = KeyValue()
        item.key = key

        if isinstance(value, (dict, list)):
            item.value = json.dumps(
                value,
                separators=(",", ":"),
                sort_keys=True,
            )
        elif isinstance(value, bool):
            item.value = "true" if value else "false"
        elif value is None:
            item.value = "null"
        else:
            item.value = str(value)

        return item

    def _publish_diagnostics(self, payload: dict[str, Any]) -> None:
        status = DiagnosticStatus()
        status.level = self._diagnostic_level(
            int(payload["thermal_status"])
        )
        status.name = "humanoid_safety/thermal_safety"
        status.hardware_id = "asimov_v1_thermal_system"
        status.message = str(payload["thermal_status_name"])

        keys = (
            "thermal_status",
            "thermal_status_name",
            "observed_thermal_status",
            "observed_thermal_status_name",
            "contract_valid",
            "input_received",
            "input_age_sec",
            "warning_source_count",
            "critical_source_count",
            "invalid_source_count",
            "warning_sources",
            "critical_sources",
            "invalid_sources",
            "actuator_temperature_semantics_approved",
            "actuator_limits_validated",
            "compute_temperature_semantics_approved",
            "compute_limits_validated",
            "production_enforcement_enabled",
            "qualification_reasons",
            "command_output_created",
            "controller_activation_requested",
        )
        status.values = [
            self._key_value(key, payload.get(key)) for key in keys
        ]

        message = DiagnosticArray()
        message.header.stamp = self.get_clock().now().to_msg()
        message.status = [status]
        self._diagnostics_publisher.publish(message)

    def _on_timer(self) -> None:
        payload = self._build_payload()

        message = String()
        message.data = json.dumps(
            payload,
            separators=(",", ":"),
            sort_keys=True,
            allow_nan=False,
        )
        self._status_publisher.publish(message)
        self._publish_diagnostics(payload)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = ThermalSafetyNode()

    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
