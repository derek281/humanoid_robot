#!/usr/bin/env python3

from __future__ import annotations

import json
import math
import sys
import time
from typing import Any, Callable, Optional

import rclpy
from humanoid_control_msgs.msg import (
    ContactState,
    FallState,
    HumanoidState,
    PowerState,
)
from rclpy.node import Node
from std_msgs.msg import Float64MultiArray, String
from std_srvs.srv import SetBool, Trigger


STATUS_UNKNOWN = 0
STATUS_OK = 1
STATUS_WARNING = 2
STATUS_VIOLATION = 3
STATUS_INVALID = 4


class IntegrationTest(Node):
    """Isolated joint-limit integration test for the command gate."""

    def __init__(self) -> None:
        super().__init__(
            "command_gate_joint_limit_integration_test"
        )

        self.status: Optional[dict[str, Any]] = None

        self.joint_limit_enabled = False
        self.joint_limit_raw = ""

        self.output_count = 0
        self.output_error = ""

        self.sync_pub = self.create_publisher(
            HumanoidState,
            "/test/humanoid/state/synchronized",
            10,
        )

        self.contact_pub = self.create_publisher(
            ContactState,
            "/test/humanoid/state/contact",
            10,
        )

        self.power_pub = self.create_publisher(
            PowerState,
            "/test/humanoid/state/power",
            10,
        )

        self.fall_pub = self.create_publisher(
            FallState,
            "/test/humanoid/state/fall",
            10,
        )

        self.candidate_pub = self.create_publisher(
            Float64MultiArray,
            "/test/humanoid/control/effort_candidate",
            10,
        )

        self.limit_pub = self.create_publisher(
            String,
            "/test/humanoid/safety/joint_limit_status",
            10,
        )

        self.status_sub = self.create_subscription(
            String,
            "/test/humanoid/safety/command_gate_status",
            self.on_status,
            10,
        )

        self.output_sub = self.create_subscription(
            Float64MultiArray,
            "/test/humanoid/safety/final_commands",
            self.on_output,
            10,
        )

        self.auth_client = self.create_client(
            SetBool,
            "/test/humanoid/safety/"
            "set_command_authorization",
        )

        self.reset_client = self.create_client(
            Trigger,
            "/test/humanoid/safety/reset_faults",
        )

        self.timer = self.create_timer(
            0.02,
            self.publish_inputs,
        )

    def on_status(self, message: String) -> None:
        try:
            value = json.loads(message.data)
        except json.JSONDecodeError:
            return

        if isinstance(value, dict):
            self.status = value

    def on_output(
        self,
        message: Float64MultiArray,
    ) -> None:
        values = [
            float(value)
            for value in message.data
        ]

        self.output_count += 1

        if len(values) != 23:
            self.output_error = (
                "OUTPUT_LENGTH_INVALID"
                f"({len(values)}!=23)"
            )
            return

        for index, value in enumerate(values):
            if not math.isfinite(value):
                self.output_error = (
                    f"OUTPUT_NONFINITE({index})"
                )
                return

            if abs(value) > 1.0e-12:
                self.output_error = (
                    "OUTPUT_NONZERO"
                    f"({index},{value})"
                )
                return

    def publish_inputs(self) -> None:
        synchronized_state = HumanoidState()

        synchronized_state.joint_state_valid = True
        synchronized_state.imu_valid = True
        synchronized_state.synchronized = True

        synchronized_state.joint_names = [
            f"test_joint_{index:02d}"
            for index in range(25)
        ]

        self.sync_pub.publish(
            synchronized_state
        )

        contact_state = ContactState()

        contact_state.estimate_valid = True
        contact_state.synchronized_inputs = True
        contact_state.support_mode = (
            ContactState.SUPPORT_DOUBLE
        )
        contact_state.left_contact = True
        contact_state.right_contact = True

        self.contact_pub.publish(contact_state)

        power_state = PowerState()

        power_state.input_fresh = True
        power_state.state_valid = True
        power_state.health_state = (
            PowerState.HEALTH_NORMAL
        )

        self.power_pub.publish(power_state)

        fall_state = FallState()

        fall_state.floating_base_fresh = True
        fall_state.contact_fresh = True
        fall_state.inputs_synchronized = True
        fall_state.floating_base_valid = True
        fall_state.contact_valid = True
        fall_state.estimate_valid = True
        fall_state.state = FallState.STATE_UPRIGHT

        self.fall_pub.publish(fall_state)

        candidate = Float64MultiArray()
        candidate.data = [0.0] * 23

        self.candidate_pub.publish(candidate)

        if self.joint_limit_enabled:
            message = String()
            message.data = self.joint_limit_raw

            self.limit_pub.publish(message)

    @staticmethod
    def payload(
        limit_status: int,
    ) -> dict[str, Any]:
        names = {
            STATUS_UNKNOWN: "UNKNOWN",
            STATUS_OK: "OK",
            STATUS_WARNING: "WARNING",
            STATUS_VIOLATION: "VIOLATION",
            STATUS_INVALID: "INVALID",
        }

        return {
            "schema_version": 1,
            "limit_status": limit_status,
            "limit_status_name":
                names[limit_status],
            "contract_valid": True,
            "state_received": True,
            "joint_state_valid": True,
            "state_synchronized": True,
            "warning_joint_count": (
                1
                if limit_status
                == STATUS_WARNING
                else 0
            ),
            "violation_joint_count": (
                1
                if limit_status
                == STATUS_VIOLATION
                else 0
            ),
        }

    def set_limit(
        self,
        limit_status: int,
    ) -> None:
        self.joint_limit_raw = json.dumps(
            self.payload(limit_status),
            separators=(",", ":"),
            sort_keys=True,
        )

        self.joint_limit_enabled = True

    def set_raw_limit(
        self,
        raw: str,
    ) -> None:
        self.joint_limit_raw = raw
        self.joint_limit_enabled = True

    def stop_limit(self) -> None:
        self.joint_limit_enabled = False

    def wait_status(
        self,
        predicate: Callable[
            [dict[str, Any]],
            bool,
        ],
        timeout_sec: float = 3.0,
    ) -> Optional[dict[str, Any]]:
        deadline = (
            time.monotonic() + timeout_sec
        )

        while time.monotonic() < deadline:
            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

            if (
                self.status is not None
                and predicate(self.status)
            ):
                return self.status

        return None

    def call_authorization(
        self,
        enabled: bool,
    ) -> tuple[bool, str]:
        request = SetBool.Request()
        request.data = enabled

        future = self.auth_client.call_async(
            request
        )

        deadline = time.monotonic() + 3.0

        while (
            not future.done()
            and time.monotonic() < deadline
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

        response = (
            future.result()
            if future.done()
            else None
        )

        if response is None:
            return False, "SERVICE_TIMEOUT"

        return (
            bool(response.success),
            str(response.message),
        )

    def call_reset(
        self,
    ) -> tuple[bool, str]:
        request = Trigger.Request()

        future = self.reset_client.call_async(
            request
        )

        deadline = time.monotonic() + 3.0

        while (
            not future.done()
            and time.monotonic() < deadline
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

        response = (
            future.result()
            if future.done()
            else None
        )

        if response is None:
            return False, "SERVICE_TIMEOUT"

        return (
            bool(response.success),
            str(response.message),
        )


def limit_result(
    status: dict[str, Any],
) -> dict[str, Any]:
    results = status.get(
        "state_gate_results",
        {},
    )

    value = results.get(
        "joint_limit_status",
        {},
    )

    if isinstance(value, dict):
        return value

    return {}


def has_reason(
    status: dict[str, Any],
    prefix: str,
) -> bool:
    reasons = limit_result(status).get(
        "reasons",
        [],
    )

    return any(
        isinstance(reason, str)
        and reason.startswith(prefix)
        for reason in reasons
    )


def show(
    passed: bool,
    name: str,
    detail: str = "",
) -> bool:
    suffix = (
        f": {detail}"
        if detail
        else ""
    )

    print(
        f"{'PASS' if passed else 'FAIL'}: "
        f"{name}{suffix}"
    )

    return passed


def main() -> int:
    rclpy.init()

    node = IntegrationTest()
    passed = True

    try:
        print()
        print(
            "================================"
            "============================"
        )
        print(
            "LAYER 04-02.05 — "
            "COMMAND-GATE JOINT-LIMIT TEST"
        )
        print(
            "================================"
            "============================"
        )

        services_ready = (
            node.auth_client.wait_for_service(
                timeout_sec=3.0
            )
        )

        services_ready = (
            services_ready
            and node.reset_client.wait_for_service(
                timeout_sec=3.0
            )
        )

        if not services_ready:
            show(
                False,
                "isolated command-gate "
                "services are available",
            )
            return 1

        status = node.wait_status(
            lambda value: (
                has_reason(
                    value,
                    "NO_MESSAGE",
                )
                and value.get(
                    "candidate_command_valid"
                ) is True
            )
        )

        passed &= show(
            status is not None,
            "missing limit input inhibits",
            "NO_MESSAGE",
        )

        node.set_limit(STATUS_OK)

        status = node.wait_status(
            lambda value: (
                limit_result(value).get(
                    "passed"
                ) is True
                and value.get(
                    "candidate_ready_for_"
                    "authorization"
                ) is True
                and value.get("mode")
                == "DISARMED_READY"
            )
        )

        passed &= show(
            status is not None,
            "OK permits readiness",
            "1=OK",
        )

        success, message = (
            node.call_authorization(True)
        )

        status = node.wait_status(
            lambda value: (
                value.get(
                    "command_authorized"
                ) is True
                and value.get("mode")
                == "ARMED_ZERO_ONLY"
            )
        )

        passed &= show(
            success and status is not None,
            "OK permits zero-only arm",
            message,
        )

        success, message = (
            node.call_authorization(False)
        )

        status = node.wait_status(
            lambda value: (
                value.get(
                    "command_authorized"
                ) is False
                and value.get(
                    "fault_latched"
                ) is False
                and value.get("mode")
                == "DISARMED_READY"
            )
        )

        passed &= show(
            success and status is not None,
            "explicit disarm succeeds",
            message,
        )

        cases = [
            (
                STATUS_WARNING,
                "LIMIT_STATUS_WARNING(1)",
                "WARNING",
            ),
            (
                STATUS_VIOLATION,
                "LIMIT_STATUS_VIOLATION(1)",
                "VIOLATION",
            ),
            (
                STATUS_INVALID,
                "LIMIT_STATUS_INVALID",
                "INVALID",
            ),
        ]

        for (
            limit_status,
            reason,
            name,
        ) in cases:
            node.set_limit(limit_status)

            status = node.wait_status(
                lambda value, expected=reason: (
                    has_reason(
                        value,
                        expected,
                    )
                    and value.get(
                        "authorization_"
                        "preconditions_met"
                    ) is False
                    and value.get("mode")
                    == "DISARMED_INHIBITED"
                )
            )

            success, message = (
                node.call_authorization(True)
            )

            passed &= show(
                status is not None
                and not success,
                f"{name} inhibits authorization",
                message,
            )

        node.set_raw_limit(
            "{malformed-json"
        )

        status = node.wait_status(
            lambda value: has_reason(
                value,
                "JSON_DECODE_ERROR",
            )
        )

        passed &= show(
            status is not None,
            "malformed JSON inhibits "
            "fail-closed",
        )

        wrong_schema = node.payload(
            STATUS_OK
        )

        wrong_schema["schema_version"] = 99

        node.set_raw_limit(
            json.dumps(
                wrong_schema,
                separators=(",", ":"),
            )
        )

        status = node.wait_status(
            lambda value: has_reason(
                value,
                "SCHEMA_VERSION_INVALID(99)",
            )
        )

        passed &= show(
            status is not None,
            "wrong schema inhibits "
            "fail-closed",
        )

        node.set_limit(STATUS_OK)

        status = node.wait_status(
            lambda value: (
                limit_result(value).get(
                    "passed"
                ) is True
                and value.get(
                    "candidate_ready_for_"
                    "authorization"
                ) is True
            )
        )

        passed &= show(
            status is not None,
            "OK recovers after "
            "invalid payloads",
        )

        node.stop_limit()

        status = node.wait_status(
            lambda value: has_reason(
                value,
                "RECEIVE_TIMEOUT",
            ),
            timeout_sec=3.0,
        )

        success, message = (
            node.call_authorization(True)
        )

        passed &= show(
            status is not None
            and not success,
            "timeout inhibits authorization",
            message,
        )

        node.set_limit(STATUS_OK)

        status = node.wait_status(
            lambda value: (
                limit_result(value).get(
                    "passed"
                ) is True
                and value.get("mode")
                == "DISARMED_READY"
            )
        )

        passed &= show(
            status is not None,
            "OK recovers after timeout",
        )

        armed, _ = (
            node.call_authorization(True)
        )

        armed_status = node.wait_status(
            lambda value: (
                value.get("mode")
                == "ARMED_ZERO_ONLY"
            )
        )

        node.set_limit(STATUS_WARNING)

        fault_status = node.wait_status(
            lambda value: (
                value.get(
                    "fault_latched"
                ) is True
                and value.get(
                    "command_authorized"
                ) is False
                and value.get("mode")
                == "FAULT_LATCHED"
            )
        )

        passed &= show(
            armed
            and armed_status is not None
            and fault_status is not None,
            "WARNING while armed "
            "disarms and latches fault",
        )

        node.set_limit(STATUS_OK)

        ready_latched = node.wait_status(
            lambda value: (
                limit_result(value).get(
                    "passed"
                ) is True
                and value.get(
                    "fault_latched"
                ) is True
            )
        )

        reset, message = node.call_reset()

        reset_status = node.wait_status(
            lambda value: (
                value.get(
                    "fault_latched"
                ) is False
                and value.get("mode")
                == "DISARMED_READY"
            )
        )

        passed &= show(
            ready_latched is not None
            and reset
            and reset_status is not None,
            "fault reset succeeds "
            "after OK recovery",
            message,
        )

        for _ in range(10):
            rclpy.spin_once(
                node,
                timeout_sec=0.05,
            )

        passed &= show(
            node.output_count > 0,
            "isolated final output "
            "is published",
            f"messages={node.output_count}",
        )

        passed &= show(
            node.output_error == "",
            "all outputs contain "
            "23 finite zeros",
            node.output_error
            or "ZERO_ONLY",
        )

        exit_code = (
            0
            if passed
            else 1
        )

        print()
        print(
            "================================"
            "============================"
        )
        print(
            "LAYER 04-02.05 TEST EXIT CODE: "
            f"{exit_code}"
        )
        print(
            "RESULT: PASS"
            if passed
            else "RESULT: FAIL"
        )
        print(
            "================================"
            "============================"
        )

        return exit_code

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    sys.exit(main())