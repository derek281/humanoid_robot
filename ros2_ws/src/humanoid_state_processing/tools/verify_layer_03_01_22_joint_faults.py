#!/usr/bin/env python3
"""Simple Layer 03-01.22 live JointState fault-injection verifier.

The verifier captures one valid JointState message, temporarily deactivates
the real joint-state broadcaster, publishes four malformed messages, checks
the aggregator diagnostics, and restores the broadcaster.
"""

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
from sensor_msgs.msg import JointState


JOINT_TOPIC = "/joint_states"
STATE_TOPIC = "/humanoid/state/synchronized"
DIAGNOSTICS_TOPIC = "/diagnostics"

JOINT_CONTROLLER = "joint_state_broadcaster"
IMU_CONTROLLER = "pelvis_imu_broadcaster"
EFFORT_CONTROLLER = "safe_effort_controller"

WAIT_TIMEOUT_SEC = 8.0


def run_command(command: list[str]) -> tuple[bool, str]:
    """Run one ROS command and remove ANSI terminal formatting."""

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
    """Return the current ros2_control controller states."""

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
    """Activate or deactivate one controller."""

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


class JointFaultVerifier(Node):
    """Publish malformed JointState messages and observe diagnostics."""

    def __init__(self) -> None:
        super().__init__(
            "layer_03_01_22_joint_fault_verifier"
        )

        self.latest_joint_state: JointState | None = None
        self.template_joint_state: JointState | None = None
        self.latest_state: HumanoidState | None = None
        self.diagnostic_values: dict[str, str] = {}

        self.joint_publisher = self.create_publisher(
            JointState,
            JOINT_TOPIC,
            qos_profile_sensor_data,
        )

        self.create_subscription(
            JointState,
            JOINT_TOPIC,
            self._on_joint_state,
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

    def _on_joint_state(
        self,
        message: JointState,
    ) -> None:
        self.latest_joint_state = copy.deepcopy(message)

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
        """Spin until the condition passes or the timeout expires."""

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
        """Capture one complete real 25-joint message."""

        captured = self.wait_for(
            lambda: (
                self.latest_joint_state is not None
                and len(self.latest_joint_state.name) == 25
                and len(self.latest_joint_state.position) == 25
                and len(self.latest_joint_state.velocity) == 25
            )
        )

        if not captured or self.latest_joint_state is None:
            return False

        self.template_joint_state = copy.deepcopy(
            self.latest_joint_state
        )

        return True

    def make_valid_message(self) -> JointState:
        """Create one fresh valid message from the captured template."""

        if self.template_joint_state is None:
            raise RuntimeError(
                "valid JointState template is unavailable"
            )

        message = copy.deepcopy(
            self.template_joint_state
        )

        message.header.stamp = (
            self.get_clock().now().to_msg()
        )

        return message

    def publish_valid_samples(
        self,
        count: int = 12,
    ) -> None:
        """Publish valid samples to refresh the aggregator cache."""

        for _ in range(count):
            self.joint_publisher.publish(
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
        """Read one integer diagnostic field."""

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
        """Find the counter for one JointState rejection code."""

        normalized_code = error_code.lower()

        for key, value in self.diagnostic_values.items():
            normalized_key = re.sub(
                r"[^a-z0-9]+",
                "_",
                key.lower(),
            )

            if (
                "joint_rejection" in normalized_key
                and normalized_code in normalized_key
            ):
                try:
                    return int(value)
                except ValueError:
                    return 0

        return 0

    def synchronized(self) -> bool:
        """Return true when both mandatory sources are valid."""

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
        mutator: Callable[[JointState], None],
    ) -> bool:
        """Publish exactly one malformed message."""

        before_total = self.diagnostic_integer(
            "joint_messages_rejected"
        )

        before_code = self.rejection_code_count(
            error_code
        )

        malformed = self.make_valid_message()
        mutator(malformed)

        self.joint_publisher.publish(malformed)

        rejected = self.wait_for(
            lambda: (
                self.diagnostic_integer(
                    "joint_messages_rejected"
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


def create_joint_count_fault(
    message: JointState,
) -> None:
    """Remove one complete joint record."""

    message.name = list(
        message.name[:-1]
    )

    message.position = list(
        message.position[:-1]
    )

    message.velocity = list(
        message.velocity[:-1]
    )

    if len(message.effort) > 0:
        message.effort = list(
            message.effort[:-1]
        )


def create_duplicate_name_fault(
    message: JointState,
) -> None:
    """Duplicate the first joint name."""

    names = list(message.name)
    names[1] = names[0]
    message.name = names


def create_position_length_fault(
    message: JointState,
) -> None:
    """Remove one position while preserving all joint names."""

    message.position = list(
        message.position[:-1]
    )


def create_nonfinite_position_fault(
    message: JointState,
) -> None:
    """Insert one NaN position."""

    positions = list(message.position)
    positions[0] = math.nan
    message.position = positions


def main() -> None:
    """Run the simple JointState fault tests."""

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
    node = JointFaultVerifier()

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
            "captured one valid 25-joint template",
        )

        report(
            node.wait_for(
                lambda: (
                    "joint_messages_rejected"
                    in node.diagnostic_values
                )
            ),
            "aggregator diagnostic counters are available",
        )

        report(
            node.wait_for(node.synchronized),
            "aggregator starts synchronized",
        )

        switched, detail = set_controller_state(
            JOINT_CONTROLLER,
            activate=False,
        )

        report(
            switched,
            "joint_state_broadcaster deactivated: "
            f"{detail}",
        )

        node.publish_valid_samples()

        report(
            node.wait_for(node.synchronized),
            "valid injected JointState accepted",
        )

        tests = [
            (
                "joint-count mismatch",
                "joint_count_mismatch",
                create_joint_count_fault,
            ),
            (
                "duplicate joint name",
                "duplicate_joint_name",
                create_duplicate_name_fault,
            ),
            (
                "position-length mismatch",
                "position_length_mismatch",
                create_position_length_fault,
            ),
            (
                "nonfinite position",
                "nonfinite_position",
                create_nonfinite_position_fault,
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
            JOINT_CONTROLLER,
            activate=True,
        )

        report(
            restored,
            "joint_state_broadcaster restored: "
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
            "SECTION 03-01.22 JOINTSTATE "
            "FAULT-INJECTION CHECK: PASS",
            flush=True,
        )
    else:
        print(
            "SECTION 03-01.22 JOINTSTATE "
            "FAULT-INJECTION CHECK: STOP "
            f"({failure_count} failed checks)",
            flush=True,
        )

        raise SystemExit(1)


if __name__ == "__main__":
    main()
