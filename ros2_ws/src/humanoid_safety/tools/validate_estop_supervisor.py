#!/usr/bin/env python3

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Callable

import rclpy
from rclpy.node import Node
from rcl_interfaces.msg import (
    Parameter,
    ParameterType,
    ParameterValue,
)
from rcl_interfaces.srv import SetParameters
from std_msgs.msg import String


STATUS_UNKNOWN = 0
STATUS_CLEAR = 1
STATUS_ACTIVE = 2
STATUS_RESET_REQUIRED = 3
STATUS_HARDWARE_FAULT = 4
STATUS_INVALID = 5


REPORT_PATH = Path(
    "/tmp/"
    "layer_04_05_04_estop_test_report.json"
)


class EstopSupervisorValidator(Node):
    def __init__(self) -> None:
        super().__init__(
            "estop_supervisor_validator"
        )

        self._latest = None
        self._message_count = 0

        self._subscription = (
            self.create_subscription(
                String,
                "/test/estop/status",
                self._on_status,
                50,
            )
        )

        self._parameter_client = self.create_client(
            SetParameters,
            "/fake_estop_hardware_node/set_parameters",
        )

        self.results = []

    def _on_status(
        self,
        message: String,
    ) -> None:
        try:
            payload = json.loads(
                message.data
            )
        except json.JSONDecodeError:
            return

        if not isinstance(payload, dict):
            return

        self._latest = payload
        self._message_count += 1

    def wait_for_services(
        self,
            timeout_sec: float = 5.0,
    ) -> bool:
        return self._parameter_client.wait_for_service(
            timeout_sec=timeout_sec
        )

    def set_scenario(
        self,
        scenario: str,
    ) -> bool:
        request = SetParameters.Request()

        request.parameters = [
            Parameter(
                name="scenario",
                value=ParameterValue(
                    type=ParameterType.PARAMETER_STRING,
                    string_value=scenario,
                ),
            )
        ]

        future = self._parameter_client.call_async(
            request
        )

        rclpy.spin_until_future_complete(
            self,
            future,
            timeout_sec=3.0,
        )

        if not future.done():
            return False

        response = future.result()

        if response is None:
            return False

        if not response.results:
            return False

        return all(
            result.successful
            for result in response.results
        )

    def wait_for(
        self,
        predicate: Callable[[dict], bool],
        timeout_sec: float = 3.0,
        require_new_message: bool = True,
    ) -> dict | None:
        start_count = self._message_count
        deadline = (
            time.monotonic()
            + timeout_sec
        )

        while time.monotonic() < deadline:
            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

            if self._latest is None:
                continue

            if (
                require_new_message
                and self._message_count
                <= start_count
            ):
                continue

            try:
                if predicate(
                    self._latest
                ):
                    return dict(
                        self._latest
                    )
            except Exception:
                pass

        return None

    @staticmethod
    def compact(
        payload: dict | None,
    ) -> dict:
        if payload is None:
            return {}

        keys = (
            "source",
            "source_class",
            "source_sequence",

            "input_received",
            "input_age_sec",

            "observed_estop_status",
            "observed_estop_status_name",

            "estop_status",
            "estop_status_name",

            "passes_estop_gate",

            "invalid_reasons",
            "hardware_fault_reasons",

            "production_qualification_complete",
        )

        return {
            key: payload.get(key)
            for key in keys
        }

    def record(
        self,
        name: str,
        passed: bool,
        payload: dict | None,
        scenario: str | None = None,
    ) -> None:
        result = {
            "name": name,
            "scenario": scenario,
            "passed": bool(passed),
            "snapshot":
                self.compact(payload),
        }

        self.results.append(
            result
        )

        print(
            f"{'PASS' if passed else 'FAIL'} "
            f"{name}"
        )

        if not passed:
            print(
                json.dumps(
                    result["snapshot"],
                    indent=2,
                    sort_keys=True,
                )
            )

    def scenario_check(
        self,
        name: str,
        scenario: str,
        predicate: Callable[[dict], bool],
        timeout_sec: float = 3.0,
    ) -> bool:

        if not self.set_scenario(
            scenario
        ):
            self.record(
                name,
                False,
                None,
                scenario,
            )
            return False

        payload = self.wait_for(
            predicate,
            timeout_sec=timeout_sec,
        )

        passed = payload is not None

        self.record(
            name,
            passed,
            payload,
            scenario,
        )

        return passed


def contains_reason(
    payload: dict,
    key: str,
    reason: str,
) -> bool:
    values = payload.get(
        key,
        [],
    )

    return (
        isinstance(values, list)
        and reason in values
    )


def contains_reason_prefix(
    payload: dict,
    key: str,
    prefix: str,
) -> bool:
    values = payload.get(
        key,
        [],
    )

    if not isinstance(values, list):
        return False

    return any(
        isinstance(item, str)
        and item.startswith(prefix)
        for item in values
    )


def main(args=None) -> int:
    rclpy.init(args=args)

    node = EstopSupervisorValidator()

    try:
        if not node.wait_for_services():
            print(
                "FAIL parameter service unavailable"
            )
            return 2

        # --------------------------------------------------------------
        # 1. Startup must be UNKNOWN because fake source defaults silent.
        # --------------------------------------------------------------

        startup = node.wait_for(
            lambda d: (
                d.get(
                    "observed_estop_status"
                )
                == STATUS_UNKNOWN
                and d.get(
                    "estop_status"
                )
                == STATUS_UNKNOWN
                and d.get(
                    "passes_estop_gate"
                )
                is False
                and d.get(
                    "input_received"
                )
                is False
            ),
            timeout_sec=3.0,
            require_new_message=False,
        )

        node.record(
            "STARTUP_UNKNOWN",
            startup is not None,
            startup,
            "silent",
        )

        # --------------------------------------------------------------
        # 2. TEST CLEAR must be observed CLEAR but effective INVALID.
        # --------------------------------------------------------------

        node.scenario_check(
            "TEST_CLEAR_DEMOTED",
            "clear",
            lambda d: (
                d.get(
                    "source_class"
                )
                == "TEST"
                and d.get(
                    "observed_estop_status"
                )
                == STATUS_CLEAR
                and d.get(
                    "estop_status"
                )
                == STATUS_INVALID
                and d.get(
                    "passes_estop_gate"
                )
                is False
                and contains_reason(
                    d,
                    "invalid_reasons",
                    "PRODUCTION_CLEAR_"
                    "QUALIFICATION_FAILED",
                )
            ),
        )

        # --------------------------------------------------------------
        # 3. Normal active E-stop.
        # --------------------------------------------------------------

        node.scenario_check(
            "ACTIVE",
            "active",
            lambda d: (
                d.get(
                    "observed_estop_status"
                )
                == STATUS_ACTIVE
                and d.get(
                    "estop_status"
                )
                == STATUS_ACTIVE
                and d.get(
                    "passes_estop_gate"
                )
                is False
            ),
        )

        # --------------------------------------------------------------
        # 4. Released button but reset/latch remains.
        # --------------------------------------------------------------

        node.scenario_check(
            "RESET_REQUIRED",
            "reset_required",
            lambda d: (
                d.get(
                    "observed_estop_status"
                )
                == STATUS_RESET_REQUIRED
                and d.get(
                    "estop_status"
                )
                == STATUS_RESET_REQUIRED
                and d.get(
                    "passes_estop_gate"
                )
                is False
            ),
        )

        # --------------------------------------------------------------
        # 5. Dual-channel disagreement.
        # --------------------------------------------------------------

        node.scenario_check(
            "CHANNEL_DISAGREEMENT",
            "channel_disagreement",
            lambda d: (
                d.get(
                    "estop_status"
                )
                == STATUS_HARDWARE_FAULT
                and contains_reason(
                    d,
                    "hardware_fault_reasons",
                    "CHANNEL_DISAGREEMENT",
                )
            ),
        )

        # --------------------------------------------------------------
        # 6. Safety-controller health fault.
        # --------------------------------------------------------------

        node.scenario_check(
            "SAFETY_CONTROLLER_FAULT",
            "safety_controller_fault",
            lambda d: (
                d.get(
                    "estop_status"
                )
                == STATUS_HARDWARE_FAULT
                and contains_reason(
                    d,
                    "hardware_fault_reasons",
                    "SAFETY_CONTROLLER_UNHEALTHY",
                )
            ),
        )

        # --------------------------------------------------------------
        # 7. Contactor remains closed while E-stop is active.
        # --------------------------------------------------------------

        node.scenario_check(
            "CONTACTOR_STUCK",
            "contactor_stuck",
            lambda d: (
                d.get(
                    "estop_status"
                )
                == STATUS_HARDWARE_FAULT
                and contains_reason(
                    d,
                    "hardware_fault_reasons",
                    "CONTACTOR_CLOSED_WHILE_"
                    "ESTOP_ACTIVE",
                )
            ),
        )

        # --------------------------------------------------------------
        # 8. Actuator power remains permitted while E-stop active.
        # --------------------------------------------------------------

        node.scenario_check(
            "POWER_PERMITTED_ACTIVE",
            "power_permitted_active",
            lambda d: (
                d.get(
                    "estop_status"
                )
                == STATUS_HARDWARE_FAULT
                and contains_reason(
                    d,
                    "hardware_fault_reasons",
                    "ACTUATOR_POWER_PERMITTED_"
                    "WHILE_ESTOP_ACTIVE",
                )
            ),
        )

        # --------------------------------------------------------------
        # 9. Source invalid.
        # --------------------------------------------------------------

        node.scenario_check(
            "SOURCE_INVALID",
            "source_invalid",
            lambda d: (
                d.get(
                    "estop_status"
                )
                == STATUS_INVALID
                and contains_reason(
                    d,
                    "invalid_reasons",
                    "SOURCE_VALID_FALSE",
                )
            ),
        )

        # --------------------------------------------------------------
        # 10. Communication failure.
        # --------------------------------------------------------------

        node.scenario_check(
            "COMMUNICATION_FAULT",
            "communication_fault",
            lambda d: (
                d.get(
                    "estop_status"
                )
                == STATUS_INVALID
                and contains_reason(
                    d,
                    "invalid_reasons",
                    "COMMUNICATION_OK_FALSE",
                )
            ),
        )

        # --------------------------------------------------------------
        # 11. Malformed JSON.
        # --------------------------------------------------------------

        node.scenario_check(
            "MALFORMED_JSON",
            "malformed_json",
            lambda d: (
                d.get(
                    "estop_status"
                )
                == STATUS_INVALID
                and contains_reason_prefix(
                    d,
                    "invalid_reasons",
                    "MALFORMED_JSON:",
                )
            ),
        )

        # --------------------------------------------------------------
        # 12. JSON root is not an object.
        # --------------------------------------------------------------

        node.scenario_check(
            "ROOT_NOT_OBJECT",
            "root_not_object",
            lambda d: (
                d.get(
                    "estop_status"
                )
                == STATUS_INVALID
                and contains_reason(
                    d,
                    "invalid_reasons",
                    "ROOT_NOT_OBJECT",
                )
            ),
        )

        # --------------------------------------------------------------
        # 13. Mandatory field omitted.
        # --------------------------------------------------------------

        node.scenario_check(
            "MISSING_REQUIRED_FIELD",
            "missing_field",
            lambda d: (
                d.get(
                    "estop_status"
                )
                == STATUS_INVALID
                and contains_reason(
                    d,
                    "invalid_reasons",
                    "MISSING_REQUIRED_FIELD:"
                    "hardware_latched",
                )
            ),
        )

        # --------------------------------------------------------------
        # 14. Required bool has wrong type.
        # --------------------------------------------------------------

        node.scenario_check(
            "WRONG_FIELD_TYPE",
            "wrong_type",
            lambda d: (
                d.get(
                    "estop_status"
                )
                == STATUS_INVALID
                and contains_reason(
                    d,
                    "invalid_reasons",
                    "INVALID_FIELD_TYPE:"
                    "hardware_estop_active",
                )
            ),
        )

        # --------------------------------------------------------------
        # 15. Unsupported input schema.
        # --------------------------------------------------------------

        node.scenario_check(
            "UNSUPPORTED_SCHEMA",
            "unsupported_schema",
            lambda d: (
                d.get(
                    "estop_status"
                )
                == STATUS_INVALID
                and contains_reason(
                    d,
                    "invalid_reasons",
                    "UNSUPPORTED_SCHEMA_VERSION",
                )
            ),
        )

        # --------------------------------------------------------------
        # 16. Invalid sequence.
        # --------------------------------------------------------------

        node.scenario_check(
            "INVALID_SEQUENCE",
            "invalid_sequence",
            lambda d: (
                d.get(
                    "estop_status"
                )
                == STATUS_INVALID
                and contains_reason(
                    d,
                    "invalid_reasons",
                    "INVALID_SEQUENCE",
                )
            ),
        )

        # --------------------------------------------------------------
        # 17. Empty source identity.
        # --------------------------------------------------------------

        node.scenario_check(
            "EMPTY_SOURCE",
            "empty_source",
            lambda d: (
                d.get(
                    "estop_status"
                )
                == STATUS_INVALID
                and contains_reason(
                    d,
                    "invalid_reasons",
                    "EMPTY_SOURCE",
                )
            ),
        )

        # --------------------------------------------------------------
        # 18. Unsupported source class.
        # --------------------------------------------------------------

        node.scenario_check(
            "UNKNOWN_SOURCE_CLASS",
            "unknown_source_class",
            lambda d: (
                d.get(
                    "estop_status"
                )
                == STATUS_INVALID
                and contains_reason(
                    d,
                    "invalid_reasons",
                    "UNKNOWN_SOURCE_CLASS",
                )
            ),
        )

        # --------------------------------------------------------------
        # Re-establish valid traffic before stale test.
        # --------------------------------------------------------------

        node.scenario_check(
            "PRE_STALE_CLEAR",
            "clear",
            lambda d: (
                d.get(
                    "observed_estop_status"
                )
                == STATUS_CLEAR
                and d.get(
                    "estop_status"
                )
                == STATUS_INVALID
            ),
        )

        # --------------------------------------------------------------
        # 19. Stop telemetry and require stale INVALID.
        # --------------------------------------------------------------

        scenario_set = node.set_scenario(
            "silent"
        )

        stale = None

        if scenario_set:
            stale = node.wait_for(
                lambda d: (
                    d.get(
                        "estop_status"
                    )
                    == STATUS_INVALID
                    and contains_reason(
                        d,
                        "invalid_reasons",
                        "ESTOP_STATE_STALE",
                    )
                ),
                timeout_sec=3.0,
            )

        node.record(
            "STALE_INPUT",
            (
                scenario_set
                and stale is not None
            ),
            stale,
            "silent",
        )

        # --------------------------------------------------------------
        # 20. Recovery after stale must work deterministically.
        # --------------------------------------------------------------

        node.scenario_check(
            "RECOVERY_AFTER_STALE",
            "active",
            lambda d: (
                d.get(
                    "observed_estop_status"
                )
                == STATUS_ACTIVE
                and d.get(
                    "estop_status"
                )
                == STATUS_ACTIVE
                and not contains_reason(
                    d,
                    "invalid_reasons",
                    "ESTOP_STATE_STALE",
                )
            ),
        )

        # --------------------------------------------------------------
        # 21. Finish in TEST CLEAR, still production-inhibited.
        # --------------------------------------------------------------

        node.scenario_check(
            "FINAL_TEST_CLEAR_DEMOTED",
            "clear",
            lambda d: (
                d.get(
                    "observed_estop_status"
                )
                == STATUS_CLEAR
                and d.get(
                    "estop_status"
                )
                == STATUS_INVALID
                and d.get(
                    "passes_estop_gate"
                )
                is False
                and d.get(
                    "production_qualification_complete"
                )
                is False
            ),
        )

        passed_count = sum(
            item["passed"]
            for item in node.results
        )

        total_count = len(
            node.results
        )

        report = {
            "layer": "04-05.04",
            "test_namespace":
                "/test/estop",
            "production_topic_used":
                False,
            "overall_pass":
                passed_count == total_count,
            "passed_count":
                passed_count,
            "total_count":
                total_count,
            "results":
                node.results,
        }

        REPORT_PATH.write_text(
            json.dumps(
                report,
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )

        print()
        print(
            f"REPORT: {REPORT_PATH}"
        )
        print(
            f"PASSED: "
            f"{passed_count}/{total_count}"
        )
        print(
            "OVERALL:",
            report["overall_pass"],
        )

        return (
            0
            if report["overall_pass"]
            else 1
        )

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
