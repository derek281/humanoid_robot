#!/usr/bin/env python3
"""Layer 03-01.23 live pelvis IMU fault-injection verifier."""

from __future__ import annotations

import copy
import math
import re
import subprocess
import time
from typing import Callable

from diagnostic_msgs.msg import DiagnosticArray
from humanoid_control_msgs.msg import HumanoidState
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, qos_profile_sensor_data
from sensor_msgs.msg import Imu


IMU_TOPIC = "/pelvis_imu_broadcaster/imu"
STATE_TOPIC = "/humanoid/state/synchronized"
DIAGNOSTICS_TOPIC = "/diagnostics"

JOINT_CONTROLLER = "joint_state_broadcaster"
IMU_CONTROLLER = "pelvis_imu_broadcaster"
EFFORT_CONTROLLER = "safe_effort_controller"

WAIT_TIMEOUT_SEC = 8.0


def run_command(command: list[str]) -> tuple[bool, str]:
    try:
        completed = subprocess.run(
            command,
            check=False,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=15.0,
        )
    except subprocess.TimeoutExpired:
        return False, "command timed out"

    output = re.sub(
        r"\x1B\[[0-?]*[ -/]*[@-~]",
        "",
        completed.stdout.replace("\r", ""),
    ).strip()

    return completed.returncode == 0, output


def controller_states() -> dict[str, str]:
    passed, output = run_command(
        [
            "ros2",
            "control",
            "list_controllers",
        ]
    )

    if not passed:
        return {}

    states: dict[str, str] = {}

    for line in output.splitlines():
        fields = line.split()

        if len(fields) < 3:
            continue

        state = fields[-1]

        if state in {
            "active",
            "inactive",
            "unconfigured",
            "finalized",
        }:
            states[fields[0]] = state

    return states


def set_controller_state(
    controller_name: str,
    activate: bool,
) -> tuple[bool, str]:
    expected = "active" if activate else "inactive"

    if controller_states().get(controller_name) == expected:
        return True, f"already {expected}"

    operation = "--activate" if activate else "--deactivate"

    passed, output = run_command(
        [
            "ros2",
            "control",
            "switch_controllers",
            operation,
            controller_name,
            "--strict",
        ]
    )

    if not passed:
        return False, output

    deadline = time.monotonic() + WAIT_TIMEOUT_SEC

    while time.monotonic() < deadline:
        if controller_states().get(controller_name) == expected:
            return True, f"reached {expected}"

        time.sleep(0.2)

    return False, f"did not reach {expected}"


class ImuFaultVerifier(Node):

    def __init__(self) -> None:
        super().__init__(
            "layer_03_01_23_imu_fault_verifier"
        )

        self.latest_imu: Imu | None = None
        self.template_imu: Imu | None = None
        self.latest_state: HumanoidState | None = None
        self.diagnostic_values: dict[str, str] = {}

        self.imu_publisher = self.create_publisher(
            Imu,
            IMU_TOPIC,
            qos_profile_sensor_data,
        )

        self.create_subscription(
            Imu,
            IMU_TOPIC,
            self._on_imu,
            qos_profile_sensor_data,
        )

        self.create_subscription(
            HumanoidState,
            STATE_TOPIC,
            self._on_state,
            QoSProfile(depth=20),
        )

        self.create_subscription(
            DiagnosticArray,
            DIAGNOSTICS_TOPIC,
            self._on_diagnostics,
            QoSProfile(depth=10),
        )

    def _on_imu(
        self,
        message: Imu,
    ) -> None:
        self.latest_imu = copy.deepcopy(message)

    def _on_state(
        self,
        message: HumanoidState,
    ) -> None:
        self.latest_state = message

    def _on_diagnostics(
        self,
        message: DiagnosticArray,
    ) -> None:
        for status in message.status:
            if status.name != "humanoid_state_aggregator":
                continue

            self.diagnostic_values = {
                item.key: item.value
                for item in status.values
            }

    def wait_for(
        self,
        predicate: Callable[[], bool],
        timeout_sec: float = WAIT_TIMEOUT_SEC,
    ) -> bool:
        deadline = time.monotonic() + timeout_sec

        while rclpy.ok() and time.monotonic() < deadline:
            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

            if predicate():
                return True

        return False

    def capture_valid_template(self) -> bool:
        captured = self.wait_for(
            lambda: self.latest_imu is not None
        )

        if not captured or self.latest_imu is None:
            return False

        self.template_imu = copy.deepcopy(
            self.latest_imu
        )

        return True

    def make_valid_message(self) -> Imu:
        if self.template_imu is None:
            raise RuntimeError(
                "valid IMU template is unavailable"
            )

        message = copy.deepcopy(
            self.template_imu
        )

        message.header.stamp = (
            self.get_clock().now().to_msg()
        )

        return message

    def publish_valid_samples(
        self,
        count: int = 12,
    ) -> None:
        for _ in range(count):
            self.imu_publisher.publish(
                self.make_valid_message()
            )

            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

    def diagnostic_integer(
        self,
        key: str,
    ) -> int:
        try:
            return int(
                self.diagnostic_values.get(
                    key,
                    "0",
                )
            )
        except ValueError:
            return 0

    def rejection_code_count(
        self,
        error_code: str,
    ) -> int:
        normalized_code = error_code.lower()

        for key, value in self.diagnostic_values.items():
            normalized_key = re.sub(
                r"[^a-z0-9]+",
                "_",
                key.lower(),
            )

            if (
                "imu_rejection" in normalized_key
                and normalized_code in normalized_key
            ):
                try:
                    return int(value)
                except ValueError:
                    return 0

        return 0

    def synchronized(self) -> bool:
        return bool(
            self.latest_state is not None
            and self.latest_state.joint_state_valid
            and self.latest_state.imu_valid
            and self.latest_state.synchronized
        )

    def test_fault(
        self,
        test_name: str,
        error_code: str,
        mutator: Callable[[Imu], None],
    ) -> bool:
        before_total = self.diagnostic_integer(
            "imu_messages_rejected"
        )

        before_code = self.rejection_code_count(
            error_code
        )

        malformed = self.make_valid_message()
        mutator(malformed)

        self.imu_publisher.publish(malformed)

        rejected = self.wait_for(
            lambda: (
                self.diagnostic_integer(
                    "imu_messages_rejected"
                )
                == before_total + 1
                and self.rejection_code_count(
                    error_code
                )
                == before_code + 1
            )
        )

        if rejected:
            print(
                f"PASS: {test_name} rejected as {error_code}",
                flush=True,
            )
        else:
            print(
                f"STOP: {test_name} was not counted as "
                f"{error_code}",
                flush=True,
            )

            print(
                "INFO: Diagnostic values:",
                self.diagnostic_values,
                flush=True,
            )

        self.publish_valid_samples()

        recovered = self.wait_for(
            self.synchronized
        )

        if recovered:
            print(
                f"PASS: recovered after {test_name}",
                flush=True,
            )
        else:
            print(
                f"STOP: did not recover after {test_name}",
                flush=True,
            )

        return rejected and recovered


def create_nonfinite_quaternion_fault(
    message: Imu,
) -> None:
    message.orientation.x = math.nan


def create_zero_quaternion_fault(
    message: Imu,
) -> None:
    message.orientation.x = 0.0
    message.orientation.y = 0.0
    message.orientation.z = 0.0
    message.orientation.w = 0.0


def create_nonfinite_angular_velocity_fault(
    message: Imu,
) -> None:
    message.angular_velocity.x = math.nan


def create_nonfinite_acceleration_fault(
    message: Imu,
) -> None:
    message.linear_acceleration.x = math.nan


def main() -> None:
    failure_count = 0

    def report(
        passed: bool,
        description: str,
    ) -> None:
        nonlocal failure_count

        if passed:
            print(
                f"PASS: {description}",
                flush=True,
            )
        else:
            print(
                f"STOP: {description}",
                flush=True,
            )
            failure_count += 1

    rclpy.init()
    node = ImuFaultVerifier()

    try:
        initial = controller_states()

        report(
            initial.get(JOINT_CONTROLLER) == "active",
            "joint_state_broadcaster starts active",
        )

        report(
            initial.get(IMU_CONTROLLER) == "active",
            "pelvis_imu_broadcaster starts active",
        )

        report(
            initial.get(EFFORT_CONTROLLER) == "inactive",
            "safe_effort_controller starts inactive",
        )

        report(
            node.capture_valid_template(),
            "captured one valid pelvis IMU template",
        )

        report(
            node.wait_for(
                lambda: (
                    "imu_messages_rejected"
                    in node.diagnostic_values
                )
            ),
            "aggregator IMU diagnostic counters are available",
        )

        report(
            node.wait_for(node.synchronized),
            "aggregator starts synchronized",
        )

        switched, detail = set_controller_state(
            IMU_CONTROLLER,
            activate=False,
        )

        report(
            switched,
            "pelvis_imu_broadcaster deactivated: "
            f"{detail}",
        )

        node.publish_valid_samples()

        report(
            node.wait_for(node.synchronized),
            "valid injected pelvis IMU accepted",
        )

        tests = [
            (
                "nonfinite quaternion",
                "nonfinite_quaternion",
                create_nonfinite_quaternion_fault,
            ),
            (
                "zero quaternion",
                "zero_quaternion_norm",
                create_zero_quaternion_fault,
            ),
            (
                "nonfinite angular velocity",
                "nonfinite_angular_velocity",
                create_nonfinite_angular_velocity_fault,
            ),
            (
                "nonfinite linear acceleration",
                "nonfinite_linear_acceleration",
                create_nonfinite_acceleration_fault,
            ),
        ]

        for test_name, error_code, mutator in tests:
            if not node.test_fault(
                test_name,
                error_code,
                mutator,
            ):
                failure_count += 1

    except Exception as error:
        report(
            False,
            f"verification aborted: {error}",
        )

    finally:
        restored, detail = set_controller_state(
            IMU_CONTROLLER,
            activate=True,
        )

        report(
            restored,
            "pelvis_imu_broadcaster restored: "
            f"{detail}",
        )

        final = controller_states()

        report(
            final.get(JOINT_CONTROLLER) == "active",
            "joint_state_broadcaster finishes active",
        )

        report(
            final.get(IMU_CONTROLLER) == "active",
            "pelvis_imu_broadcaster finishes active",
        )

        report(
            final.get(EFFORT_CONTROLLER) == "inactive",
            "safe_effort_controller finishes inactive",
        )

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

    if failure_count == 0:
        print(
            "SECTION 03-01.23 PELVIS IMU "
            "FAULT-INJECTION CHECK: PASS",
            flush=True,
        )
    else:
        print(
            "SECTION 03-01.23 PELVIS IMU "
            "FAULT-INJECTION CHECK: STOP "
            f"({failure_count} failed checks)",
            flush=True,
        )

        raise SystemExit(1)


if __name__ == "__main__":
    main()
