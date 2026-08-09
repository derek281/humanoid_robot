#!/usr/bin/env python3

from __future__ import annotations

import json
import math
from pathlib import Path
import time
from typing import Any
from typing import Callable
from typing import Optional

import rclpy

from humanoid_control_msgs.msg import ContactState
from humanoid_control_msgs.msg import FallState
from humanoid_control_msgs.msg import HumanoidState
from humanoid_control_msgs.msg import PowerState

from rclpy.node import Node

from std_msgs.msg import Float64MultiArray
from std_msgs.msg import String

from std_srvs.srv import SetBool
from std_srvs.srv import Trigger


TEST_ROOT = "/test/layer_04_05_06"

REPORT_PATH = Path(
    "/tmp/layer_04_05_06_estop_command_gate_report.json"
)


ESTOP_UNKNOWN = 0
ESTOP_CLEAR = 1
ESTOP_ACTIVE = 2
ESTOP_RESET_REQUIRED = 3
ESTOP_HARDWARE_FAULT = 4
ESTOP_INVALID = 5


class EstopCommandGateValidator(Node):

    def __init__(self) -> None:
        super().__init__(
            "estop_command_gate_validator"
        )

        self._latest_status: Optional[
            dict[str, Any]
        ] = None

        self._latest_final_command: Optional[
            list[float]
        ] = None

        self._estop_scenario = "UNKNOWN"

        self._source_sequence = 0

        self._results: list[
            dict[str, Any]
        ] = []

        self._joint_names = [
            f"test_joint_{index:02d}"
            for index in range(25)
        ]

        self._synchronized_state_pub = (
            self.create_publisher(
                HumanoidState,
                f"{TEST_ROOT}/state/synchronized",
                10,
            )
        )

        self._contact_state_pub = (
            self.create_publisher(
                ContactState,
                f"{TEST_ROOT}/state/contact",
                10,
            )
        )

        self._power_state_pub = (
            self.create_publisher(
                PowerState,
                f"{TEST_ROOT}/state/power",
                10,
            )
        )

        self._fall_state_pub = (
            self.create_publisher(
                FallState,
                f"{TEST_ROOT}/state/fall",
                10,
            )
        )

        self._joint_limit_pub = (
            self.create_publisher(
                String,
                f"{TEST_ROOT}/safety/"
                "joint_limit_status",
                10,
            )
        )

        self._effort_limit_pub = (
            self.create_publisher(
                String,
                f"{TEST_ROOT}/safety/"
                "effort_limit_status",
                10,
            )
        )

        self._thermal_pub = (
            self.create_publisher(
                String,
                f"{TEST_ROOT}/safety/"
                "thermal_status",
                10,
            )
        )

        self._estop_pub = (
            self.create_publisher(
                String,
                f"{TEST_ROOT}/safety/"
                "estop_status",
                10,
            )
        )

        self._candidate_pub = (
            self.create_publisher(
                Float64MultiArray,
                f"{TEST_ROOT}/control/"
                "effort_candidate",
                10,
            )
        )

        self._status_sub = (
            self.create_subscription(
                String,
                f"{TEST_ROOT}/command_gate_status",
                self._on_status,
                10,
            )
        )

        self._final_command_sub = (
            self.create_subscription(
                Float64MultiArray,
                f"{TEST_ROOT}/final_commands",
                self._on_final_command,
                10,
            )
        )

        self._authorization_client = (
            self.create_client(
                SetBool,
                f"{TEST_ROOT}/"
                "set_command_authorization",
            )
        )

        self._reset_client = (
            self.create_client(
                Trigger,
                f"{TEST_ROOT}/reset_faults",
            )
        )

        self._publish_timer = (
            self.create_timer(
                0.02,
                self._publish_test_inputs,
            )
        )

    # --------------------------------------------------------------
    # ROS callbacks
    # --------------------------------------------------------------

    def _on_status(
        self,
        message: String,
    ) -> None:
        try:
            payload = json.loads(
                message.data
            )

        except (
            json.JSONDecodeError,
            TypeError,
        ):
            return

        if isinstance(
            payload,
            dict,
        ):
            self._latest_status = payload

    def _on_final_command(
        self,
        message: Float64MultiArray,
    ) -> None:
        self._latest_final_command = [
            float(value)
            for value in message.data
        ]

    # --------------------------------------------------------------
    # Healthy non-E-stop test inputs
    # --------------------------------------------------------------

    def _publish_synchronized_state(
        self,
    ) -> None:
        message = HumanoidState()

        message.joint_state_valid = True
        message.imu_valid = True
        message.synchronized = True

        message.joint_names = list(
            self._joint_names
        )

        self._synchronized_state_pub.publish(
            message
        )

    def _publish_contact_state(
        self,
    ) -> None:
        message = ContactState()

        message.estimate_valid = True
        message.synchronized_inputs = True

        message.support_mode = (
            ContactState.SUPPORT_DOUBLE
        )

        message.left_contact = True
        message.right_contact = True

        self._contact_state_pub.publish(
            message
        )

    def _publish_power_state(
        self,
    ) -> None:
        message = PowerState()

        message.input_fresh = True
        message.state_valid = True

        message.health_state = (
            PowerState.HEALTH_NORMAL
        )

        self._power_state_pub.publish(
            message
        )

    def _publish_fall_state(
        self,
    ) -> None:
        message = FallState()

        message.floating_base_fresh = True
        message.contact_fresh = True

        message.inputs_synchronized = True

        message.floating_base_valid = True
        message.contact_valid = True

        message.estimate_valid = True

        message.state = (
            FallState.STATE_UPRIGHT
        )

        self._fall_state_pub.publish(
            message
        )

    @staticmethod
    def _string_message(
        payload: dict[str, Any],
    ) -> String:
        message = String()

        message.data = json.dumps(
            payload,
            separators=(",", ":"),
            sort_keys=True,
        )

        return message

    def _publish_joint_limit_status(
        self,
    ) -> None:
        payload = {
            "schema_version": 1,

            "limit_status": 1,
            "limit_status_name": "OK",

            "contract_valid": True,

            "state_received": True,
            "joint_state_valid": True,
            "state_synchronized": True,

            "warning_joint_count": 0,
            "violation_joint_count": 0,
        }

        self._joint_limit_pub.publish(
            self._string_message(
                payload
            )
        )

    def _publish_effort_limit_status(
        self,
    ) -> None:
        payload = {
            "schema_version": 1,

            "limit_status": 1,
            "limit_status_name": "OK",

            "observed_limit_status": 1,
            "observed_limit_status_name":
                "OK",

            "contract_valid": True,

            "state_received": True,
            "joint_state_valid": True,
            "effort_valid": True,
            "state_synchronized": True,

            "warning_joint_count": 0,
            "violation_joint_count": 0,

            "hardware_specification_complete":
                True,

            "hardware_torque_limits_validated":
                True,

            "backend_semantics_approved":
                True,

            "peak_duration_validated":
                True,

            "production_enforcement_enabled":
                True,

            "qualification_reasons": [],
        }

        self._effort_limit_pub.publish(
            self._string_message(
                payload
            )
        )

    def _publish_thermal_status(
        self,
    ) -> None:
        payload = {
            "schema_version": 1,

            "thermal_status": 1,
            "thermal_status_name": "OK",

            "observed_thermal_status": 1,
            "observed_thermal_status_name":
                "OK",

            "contract_valid": True,
            "input_received": True,

            "warning_source_count": 0,
            "critical_source_count": 0,
            "invalid_source_count": 0,

            "warning_sources": [],
            "critical_sources": [],
            "invalid_sources": [],

            "actuator_temperature_semantics_approved":
                True,

            "actuator_limits_validated":
                True,

            "compute_temperature_semantics_approved":
                True,

            "compute_limits_validated":
                True,

            "production_enforcement_enabled":
                True,

            "qualification_reasons": [],
        }

        self._thermal_pub.publish(
            self._string_message(
                payload
            )
        )

    def _publish_candidate(
        self,
    ) -> None:
        message = Float64MultiArray()

        message.data = [
            0.0
            for _ in range(23)
        ]

        self._candidate_pub.publish(
            message
        )

    # --------------------------------------------------------------
    # Synthetic supervisory E-stop status
    # --------------------------------------------------------------

    def _estop_payload(
        self,
    ) -> dict[str, Any]:

        self._source_sequence += 1

        scenario = self._estop_scenario

        common = {
            "schema_version": 1,

            "authorization_policy":
                "ONLY_ESTOP_CLEAR_PASSES",

            "contract_valid": True,

            "passive_observer": True,

            "physical_estop_reset_requested":
                False,

            "contactor_close_requested":
                False,

            "actuator_power_enable_requested":
                False,

            "automatic_rearm_requested":
                False,

            "controller_activation_requested":
                False,

            "command_output_created":
                False,

            "source_sequence":
                self._source_sequence,

            "hardware_fault_reasons": [],

            "invalid_reasons": [],

            "qualification_reasons": [],
        }

        if scenario == "UNKNOWN":
            common.update(
                {
                    "input_received": False,

                    "source": None,
                    "source_class": None,

                    "observed_estop_status":
                        ESTOP_UNKNOWN,

                    "observed_estop_status_name":
                        "UNKNOWN",

                    "estop_status":
                        ESTOP_UNKNOWN,

                    "estop_status_name":
                        "UNKNOWN",

                    "passes_estop_gate":
                        False,

                    "production_qualification_complete":
                        False,

                    "invalid_reasons": [
                        "NO_ESTOP_STATE_MESSAGE"
                    ],
                }
            )

            return common

        if scenario == "CLEAR":
            common.update(
                {
                    "input_received": True,

                    "source":
                        "TEST_ONLY_SYNTHETIC_"
                        "PRODUCTION_CLASS_STATUS",

                    "source_class":
                        "PRODUCTION",

                    "observed_estop_status":
                        ESTOP_CLEAR,

                    "observed_estop_status_name":
                        "CLEAR",

                    "estop_status":
                        ESTOP_CLEAR,

                    "estop_status_name":
                        "CLEAR",

                    "passes_estop_gate":
                        True,

                    "production_qualification_complete":
                        True,
                }
            )

            return common

        if scenario == "ACTIVE":
            common.update(
                {
                    "input_received": True,

                    "source":
                        "TEST_ONLY_SYNTHETIC_"
                        "PRODUCTION_CLASS_STATUS",

                    "source_class":
                        "PRODUCTION",

                    "observed_estop_status":
                        ESTOP_ACTIVE,

                    "observed_estop_status_name":
                        "ACTIVE",

                    "estop_status":
                        ESTOP_ACTIVE,

                    "estop_status_name":
                        "ACTIVE",

                    "passes_estop_gate":
                        False,

                    "production_qualification_complete":
                        True,
                }
            )

            return common

        if scenario == "RESET_REQUIRED":
            common.update(
                {
                    "input_received": True,

                    "source":
                        "TEST_ONLY_SYNTHETIC_"
                        "PRODUCTION_CLASS_STATUS",

                    "source_class":
                        "PRODUCTION",

                    "observed_estop_status":
                        ESTOP_RESET_REQUIRED,

                    "observed_estop_status_name":
                        "RESET_REQUIRED",

                    "estop_status":
                        ESTOP_RESET_REQUIRED,

                    "estop_status_name":
                        "RESET_REQUIRED",

                    "passes_estop_gate":
                        False,

                    "production_qualification_complete":
                        True,
                }
            )

            return common

        if scenario == "HARDWARE_FAULT":
            common.update(
                {
                    "input_received": True,

                    "source":
                        "TEST_ONLY_SYNTHETIC_"
                        "PRODUCTION_CLASS_STATUS",

                    "source_class":
                        "PRODUCTION",

                    "observed_estop_status":
                        ESTOP_HARDWARE_FAULT,

                    "observed_estop_status_name":
                        "HARDWARE_FAULT",

                    "estop_status":
                        ESTOP_HARDWARE_FAULT,

                    "estop_status_name":
                        "HARDWARE_FAULT",

                    "passes_estop_gate":
                        False,

                    "production_qualification_complete":
                        True,

                    "hardware_fault_reasons": [
                        "SYNTHETIC_TEST_"
                        "HARDWARE_FAULT"
                    ],
                }
            )

            return common

        if scenario == "TEST_CLEAR_DEMOTED":
            common.update(
                {
                    "input_received": True,

                    "source":
                        "TEST_ONLY_SYNTHETIC_"
                        "TEST_CLASS_STATUS",

                    "source_class":
                        "TEST",

                    "observed_estop_status":
                        ESTOP_CLEAR,

                    "observed_estop_status_name":
                        "CLEAR",

                    "estop_status":
                        ESTOP_INVALID,

                    "estop_status_name":
                        "INVALID",

                    "passes_estop_gate":
                        False,

                    "production_qualification_complete":
                        False,

                    "invalid_reasons": [
                        "PRODUCTION_CLEAR_"
                        "QUALIFICATION_FAILED"
                    ],

                    "qualification_reasons": [
                        "SOURCE_CLASS_NOT_PRODUCTION"
                    ],
                }
            )

            return common

        common.update(
            {
                "input_received": True,

                "source":
                    "TEST_ONLY_SYNTHETIC_"
                    "STATUS",

                "source_class":
                    "TEST",

                "observed_estop_status":
                    ESTOP_INVALID,

                "observed_estop_status_name":
                    "INVALID",

                "estop_status":
                    ESTOP_INVALID,

                "estop_status_name":
                    "INVALID",

                "passes_estop_gate":
                    False,

                "production_qualification_complete":
                    False,

                "invalid_reasons": [
                    "UNKNOWN_TEST_SCENARIO"
                ],
            }
        )

        return common

    def _publish_estop_status(
        self,
    ) -> None:

        # STALE intentionally stops only the E-stop
        # supervisory-status stream.
        if self._estop_scenario == "STALE":
            return

        payload = self._estop_payload()

        self._estop_pub.publish(
            self._string_message(
                payload
            )
        )

    def _publish_test_inputs(
        self,
    ) -> None:
        self._publish_synchronized_state()
        self._publish_contact_state()
        self._publish_power_state()
        self._publish_fall_state()

        self._publish_joint_limit_status()
        self._publish_effort_limit_status()
        self._publish_thermal_status()

        self._publish_estop_status()

        self._publish_candidate()

    # --------------------------------------------------------------
    # Test helpers
    # --------------------------------------------------------------

    def _set_estop_scenario(
        self,
        scenario: str,
    ) -> None:
        self._estop_scenario = scenario

        self.get_logger().info(
            f"E-stop test scenario -> {scenario}"
        )

    def _wait_until(
        self,
        predicate: Callable[[], bool],
        timeout_sec: float = 3.0,
    ) -> bool:

        deadline = (
            time.monotonic()
            + timeout_sec
        )

        while time.monotonic() < deadline:

            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

            try:
                if predicate():
                    return True

            except (
                KeyError,
                TypeError,
                AttributeError,
            ):
                pass

        return False

    def _status_estop_result(
        self,
    ) -> Optional[
        dict[str, Any]
    ]:

        if not isinstance(
            self._latest_status,
            dict,
        ):
            return None

        state_results = (
            self._latest_status.get(
                "state_gate_results"
            )
        )

        if not isinstance(
            state_results,
            dict,
        ):
            return None

        result = state_results.get(
            "estop_status"
        )

        if not isinstance(
            result,
            dict,
        ):
            return None

        return result

    def _status_has_estop_reason(
        self,
        prefix: str,
    ) -> bool:

        result = (
            self._status_estop_result()
        )

        if result is None:
            return False

        reasons = result.get(
            "reasons",
            [],
        )

        if not isinstance(
            reasons,
            list,
        ):
            return False

        return any(
            str(reason).startswith(
                prefix
            )
            for reason in reasons
        )

    def _estop_passed(
        self,
    ) -> bool:

        result = (
            self._status_estop_result()
        )

        if result is None:
            return False

        return (
            result.get("passed")
            is True
        )

    def _mode_is(
        self,
        expected: str,
    ) -> bool:

        if not isinstance(
            self._latest_status,
            dict,
        ):
            return False

        return (
            self._latest_status.get(
                "mode"
            )
            == expected
        )

    def _authorized_is(
        self,
        expected: bool,
    ) -> bool:

        if not isinstance(
            self._latest_status,
            dict,
        ):
            return False

        return (
            self._latest_status.get(
                "command_authorized"
            )
            is expected
        )

    def _fault_latched_is(
        self,
        expected: bool,
    ) -> bool:

        if not isinstance(
            self._latest_status,
            dict,
        ):
            return False

        return (
            self._latest_status.get(
                "fault_latched"
            )
            is expected
        )

    def _final_output_is_zero(
        self,
    ) -> bool:

        values = (
            self._latest_final_command
        )

        if values is None:
            return False

        if len(values) != 23:
            return False

        return all(
            math.isfinite(value)
            and abs(value) <= 1.0e-12
            for value in values
        )

    def _record(
        self,
        name: str,
        passed: bool,
        detail: str = "",
    ) -> None:

        result = {
            "name": name,
            "passed": bool(passed),
            "detail": detail,
        }

        self._results.append(
            result
        )

        print(
            (
                "PASS"
                if passed
                else "FAIL"
            ),
            name,
            (
                f"- {detail}"
                if detail
                else ""
            ),
        )

    def _call_authorization(
        self,
        enable: bool,
    ) -> tuple[
        bool,
        str,
    ]:

        request = SetBool.Request()
        request.data = enable

        future = (
            self._authorization_client.call_async(
                request
            )
        )

        deadline = (
            time.monotonic()
            + 3.0
        )

        while (
            not future.done()
            and time.monotonic() < deadline
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

        if not future.done():
            return (
                False,
                "SERVICE_TIMEOUT",
            )

        response = future.result()

        if response is None:
            return (
                False,
                "NO_RESPONSE",
            )

        return (
            bool(response.success),
            str(response.message),
        )

    def _call_reset(
        self,
    ) -> tuple[
        bool,
        str,
    ]:

        request = Trigger.Request()

        future = (
            self._reset_client.call_async(
                request
            )
        )

        deadline = (
            time.monotonic()
            + 3.0
        )

        while (
            not future.done()
            and time.monotonic() < deadline
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

        if not future.done():
            return (
                False,
                "SERVICE_TIMEOUT",
            )

        response = future.result()

        if response is None:
            return (
                False,
                "NO_RESPONSE",
            )

        return (
            bool(response.success),
            str(response.message),
        )

    def _wait_ready(
        self,
    ) -> bool:
        return self._wait_until(
            lambda: (
                self._mode_is(
                    "DISARMED_READY"
                )
                and self._authorized_is(
                    False
                )
                and self._fault_latched_is(
                    False
                )
                and self._estop_passed()
            ),
            timeout_sec=4.0,
        )

    def _wait_armed(
        self,
    ) -> bool:
        return self._wait_until(
            lambda: (
                self._mode_is(
                    "ARMED_ZERO_ONLY"
                )
                and self._authorized_is(
                    True
                )
                and self._fault_latched_is(
                    False
                )
                and self._estop_passed()
            ),
            timeout_sec=3.0,
        )

    def _wait_latched_with_reason(
        self,
        reason_prefix: str,
        timeout_sec: float = 3.0,
    ) -> bool:

        return self._wait_until(
            lambda: (
                self._mode_is(
                    "FAULT_LATCHED"
                )
                and self._authorized_is(
                    False
                )
                and self._fault_latched_is(
                    True
                )
                and self._status_has_estop_reason(
                    reason_prefix
                )
            ),
            timeout_sec=timeout_sec,
        )

    # --------------------------------------------------------------
    # Main deterministic campaign
    # --------------------------------------------------------------

    def run_validation(
        self,
    ) -> bool:

        services_ready = (
            self._authorization_client
            .wait_for_service(
                timeout_sec=5.0
            )
            and self._reset_client
            .wait_for_service(
                timeout_sec=5.0
            )
        )

        self._record(
            "SERVICES_AVAILABLE",
            services_ready,
        )

        if not services_ready:
            return self._finish()

        # ----------------------------------------------------------
        # 1. UNKNOWN must inhibit.
        # ----------------------------------------------------------

        self._set_estop_scenario(
            "UNKNOWN"
        )

        unknown_ok = self._wait_until(
            lambda: (
                self._mode_is(
                    "DISARMED_INHIBITED"
                )
                and self._authorized_is(
                    False
                )
                and self._status_has_estop_reason(
                    "ESTOP_STATUS_UNKNOWN"
                )
            ),
            timeout_sec=4.0,
        )

        self._record(
            "STARTUP_UNKNOWN_INHIBITS",
            unknown_ok,
        )

        # ----------------------------------------------------------
        # 2. Synthetic qualified CLEAR makes test gate ready.
        # ----------------------------------------------------------

        self._set_estop_scenario(
            "CLEAR"
        )

        ready = self._wait_ready()

        self._record(
            "SYNTHETIC_CLEAR_READY",
            ready,
        )

        self._record(
            "ZERO_OUTPUT_WHILE_DISARMED",
            self._wait_until(
                self._final_output_is_zero,
                timeout_sec=2.0,
            ),
        )

        # ----------------------------------------------------------
        # 3. Explicit authorization only.
        # ----------------------------------------------------------

        arm_success, arm_message = (
            self._call_authorization(
                True
            )
        )

        armed = (
            arm_success
            and self._wait_armed()
        )

        self._record(
            "EXPLICIT_ARM_REQUIRED",
            armed,
            arm_message,
        )

        # ----------------------------------------------------------
        # 4. ACTIVE while armed -> FAULT_LATCHED.
        # ----------------------------------------------------------

        self._set_estop_scenario(
            "ACTIVE"
        )

        active_latched = (
            self._wait_latched_with_reason(
                "ESTOP_STATUS_ACTIVE"
            )
        )

        self._record(
            "ACTIVE_LATCHES_FAULT",
            active_latched,
        )

        self._record(
            "ZERO_OUTPUT_AFTER_ACTIVE",
            self._wait_until(
                self._final_output_is_zero,
                timeout_sec=2.0,
            ),
        )

        # CLEAR alone must not re-arm or clear the fault latch.
        self._set_estop_scenario(
            "CLEAR"
        )

        clear_but_latched = (
            self._wait_until(
                lambda: (
                    self._estop_passed()
                    and self._mode_is(
                        "FAULT_LATCHED"
                    )
                    and self._authorized_is(
                        False
                    )
                    and self._fault_latched_is(
                        True
                    )
                ),
                timeout_sec=3.0,
            )
        )

        self._record(
            "ACTIVE_RECOVERY_NO_AUTO_REARM",
            clear_but_latched,
        )

        blocked_success, blocked_message = (
            self._call_authorization(
                True
            )
        )

        self._record(
            "ARM_BLOCKED_WHILE_LATCHED",
            (
                not blocked_success
                and "fault is latched"
                in blocked_message.lower()
            ),
            blocked_message,
        )

        reset_success, reset_message = (
            self._call_reset()
        )

        reset_ready = (
            reset_success
            and self._wait_ready()
        )

        self._record(
            "EXPLICIT_RESET_AFTER_ACTIVE",
            reset_ready,
            reset_message,
        )

        self._record(
            "RESET_DOES_NOT_AUTO_ARM",
            (
                self._authorized_is(
                    False
                )
                and self._mode_is(
                    "DISARMED_READY"
                )
            ),
        )

        # ----------------------------------------------------------
        # 5. RESET_REQUIRED while armed.
        # ----------------------------------------------------------

        arm_success, arm_message = (
            self._call_authorization(
                True
            )
        )

        self._record(
            "REARM_BEFORE_RESET_REQUIRED",
            (
                arm_success
                and self._wait_armed()
            ),
            arm_message,
        )

        self._set_estop_scenario(
            "RESET_REQUIRED"
        )

        self._record(
            "RESET_REQUIRED_LATCHES_FAULT",
            self._wait_latched_with_reason(
                "ESTOP_STATUS_RESET_REQUIRED"
            ),
        )

        self._set_estop_scenario(
            "CLEAR"
        )

        self._record(
            "RESET_REQUIRED_RECOVERY_NO_REARM",
            self._wait_until(
                lambda: (
                    self._estop_passed()
                    and self._fault_latched_is(
                        True
                    )
                    and self._authorized_is(
                        False
                    )
                ),
                timeout_sec=3.0,
            ),
        )

        reset_success, reset_message = (
            self._call_reset()
        )

        self._record(
            "RESET_AFTER_RESET_REQUIRED",
            (
                reset_success
                and self._wait_ready()
            ),
            reset_message,
        )

        # ----------------------------------------------------------
        # 6. HARDWARE_FAULT while armed.
        # ----------------------------------------------------------

        arm_success, arm_message = (
            self._call_authorization(
                True
            )
        )

        self._record(
            "REARM_BEFORE_HARDWARE_FAULT",
            (
                arm_success
                and self._wait_armed()
            ),
            arm_message,
        )

        self._set_estop_scenario(
            "HARDWARE_FAULT"
        )

        self._record(
            "HARDWARE_FAULT_LATCHES",
            self._wait_latched_with_reason(
                "ESTOP_STATUS_HARDWARE_FAULT"
            ),
        )

        self._set_estop_scenario(
            "CLEAR"
        )

        self._record(
            "HARDWARE_FAULT_RECOVERY_NO_REARM",
            self._wait_until(
                lambda: (
                    self._estop_passed()
                    and self._fault_latched_is(
                        True
                    )
                    and self._authorized_is(
                        False
                    )
                ),
                timeout_sec=3.0,
            ),
        )

        reset_success, reset_message = (
            self._call_reset()
        )

        self._record(
            "RESET_AFTER_HARDWARE_FAULT",
            (
                reset_success
                and self._wait_ready()
            ),
            reset_message,
        )

        # ----------------------------------------------------------
        # 7. TEST CLEAR demoted to INVALID.
        # ----------------------------------------------------------

        arm_success, arm_message = (
            self._call_authorization(
                True
            )
        )

        self._record(
            "REARM_BEFORE_TEST_CLEAR",
            (
                arm_success
                and self._wait_armed()
            ),
            arm_message,
        )

        self._set_estop_scenario(
            "TEST_CLEAR_DEMOTED"
        )

        self._record(
            "TEST_CLEAR_DEMOTED_LATCHES",
            self._wait_latched_with_reason(
                "ESTOP_STATUS_INVALID"
            ),
        )

        self._set_estop_scenario(
            "CLEAR"
        )

        self._record(
            "TEST_CLEAR_RECOVERY_NO_REARM",
            self._wait_until(
                lambda: (
                    self._estop_passed()
                    and self._fault_latched_is(
                        True
                    )
                    and self._authorized_is(
                        False
                    )
                ),
                timeout_sec=3.0,
            ),
        )

        reset_success, reset_message = (
            self._call_reset()
        )

        self._record(
            "RESET_AFTER_TEST_CLEAR",
            (
                reset_success
                and self._wait_ready()
            ),
            reset_message,
        )

        # ----------------------------------------------------------
        # 8. E-stop supervisory stream goes stale while armed.
        # ----------------------------------------------------------

        arm_success, arm_message = (
            self._call_authorization(
                True
            )
        )

        self._record(
            "REARM_BEFORE_STALE",
            (
                arm_success
                and self._wait_armed()
            ),
            arm_message,
        )

        self._set_estop_scenario(
            "STALE"
        )

        stale_latched = (
            self._wait_latched_with_reason(
                "RECEIVE_TIMEOUT",
                timeout_sec=4.0,
            )
        )

        self._record(
            "STALE_ESTOP_LATCHES_FAULT",
            stale_latched,
        )

        self._record(
            "ZERO_OUTPUT_DURING_STALE",
            self._wait_until(
                self._final_output_is_zero,
                timeout_sec=2.0,
            ),
        )

        # Resume CLEAR messages.
        self._set_estop_scenario(
            "CLEAR"
        )

        stale_recovered_no_rearm = (
            self._wait_until(
                lambda: (
                    self._estop_passed()
                    and self._mode_is(
                        "FAULT_LATCHED"
                    )
                    and self._fault_latched_is(
                        True
                    )
                    and self._authorized_is(
                        False
                    )
                ),
                timeout_sec=3.0,
            )
        )

        self._record(
            "STALE_RECOVERY_NO_AUTO_REARM",
            stale_recovered_no_rearm,
        )

        reset_success, reset_message = (
            self._call_reset()
        )

        final_reset_ready = (
            reset_success
            and self._wait_ready()
        )

        self._record(
            "RESET_AFTER_STALE",
            final_reset_ready,
            reset_message,
        )

        self._record(
            "FINAL_RESET_STILL_DISARMED",
            (
                self._authorized_is(
                    False
                )
                and self._mode_is(
                    "DISARMED_READY"
                )
            ),
        )

        # ----------------------------------------------------------
        # 9. Explicit final re-arm and explicit final disarm.
        # ----------------------------------------------------------

        arm_success, arm_message = (
            self._call_authorization(
                True
            )
        )

        final_armed = (
            arm_success
            and self._wait_armed()
        )

        self._record(
            "EXPLICIT_FINAL_REARM",
            final_armed,
            arm_message,
        )

        disarm_success, disarm_message = (
            self._call_authorization(
                False
            )
        )

        final_disarmed = (
            disarm_success
            and self._wait_until(
                lambda: (
                    self._authorized_is(
                        False
                    )
                    and not self._fault_latched_is(
                        True
                    )
                ),
                timeout_sec=2.0,
            )
        )

        self._record(
            "EXPLICIT_FINAL_DISARM",
            final_disarmed,
            disarm_message,
        )

        self._record(
            "FINAL_ZERO_OUTPUT",
            self._wait_until(
                self._final_output_is_zero,
                timeout_sec=2.0,
            ),
        )

        return self._finish()

    # --------------------------------------------------------------
    # Report
    # --------------------------------------------------------------

    def _finish(
        self,
    ) -> bool:

        passed_count = sum(
            1
            for result in self._results
            if result["passed"]
        )

        total_count = len(
            self._results
        )

        overall_pass = (
            total_count > 0
            and passed_count == total_count
        )

        report = {
            "layer": "04-05.06",

            "test_namespace":
                TEST_ROOT,

            "production_topics_used":
                False,

            "synthetic_production_class_status":
                True,

            "synthetic_status_is_production_evidence":
                False,

            "production_hardware_qualification_modified":
                False,

            "passed_count":
                passed_count,

            "total_count":
                total_count,

            "overall_pass":
                overall_pass,

            "results":
                self._results,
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
            f"OVERALL: {overall_pass}"
        )

        return overall_pass


def main() -> None:
    rclpy.init()

    node = (
        EstopCommandGateValidator()
    )

    exit_code = 1

    try:
        overall_pass = (
            node.run_validation()
        )

        exit_code = (
            0
            if overall_pass
            else 1
        )

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

    raise SystemExit(
        exit_code
    )


if __name__ == "__main__":
    main()