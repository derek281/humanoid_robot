"""Layer 03-01.21 runtime source-loss and recovery verification.

This verifier:
- observes /humanoid/state/synchronized and /diagnostics;
- deactivates and reactivates joint_state_broadcaster;
- deactivates and reactivates pelvis_imu_broadcaster;
- verifies simultaneous source loss;
- calls MuJoCo reset_world while sources are inactive;
- verifies automatic recovery;
- never activates safe_effort_controller.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import subprocess
import time
from typing import Callable

from ament_index_python.packages import get_package_share_directory
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus
from humanoid_control_msgs.msg import HumanoidState
import rclpy
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from rosidl_runtime_py.utilities import get_service

from humanoid_state_processing.contract_loader import (
    load_and_validate_configuration,
)


JOINT_CONTROLLER = "joint_state_broadcaster"
IMU_CONTROLLER = "pelvis_imu_broadcaster"
EFFORT_CONTROLLER = "safe_effort_controller"

STATE_TOPIC = "/humanoid/state/synchronized"
DIAGNOSTICS_TOPIC = "/diagnostics"
RESET_SERVICE = "/mujoco_ros2_control_node/reset_world"

STATE_TIMEOUT_SEC = 8.0
DIAGNOSTIC_TIMEOUT_SEC = 10.0
CONTROLLER_TIMEOUT_SEC = 8.0
SERVICE_TIMEOUT_SEC = 10.0


@dataclass(frozen=True)
class DiagnosticRecord:
    """One aggregator diagnostic observation."""

    level: object
    message: str
    values: dict[str, str]


class ResilienceObserver(Node):
    """Collect aggregator state and diagnostics."""

    def __init__(self) -> None:
        super().__init__(
            "layer_03_01_21_runtime_resilience_verifier"
        )

        qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=200,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.states: list[HumanoidState] = []
        self.diagnostics: list[DiagnosticRecord] = []

        self.create_subscription(
            HumanoidState,
            STATE_TOPIC,
            self._state_callback,
            qos,
        )

        self.create_subscription(
            DiagnosticArray,
            DIAGNOSTICS_TOPIC,
            self._diagnostic_callback,
            qos,
        )

    def _state_callback(
        self,
        message: HumanoidState,
    ) -> None:
        self.states.append(message)

    def _diagnostic_callback(
        self,
        message: DiagnosticArray,
    ) -> None:
        for status in message.status:
            if status.name != "humanoid_state_aggregator":
                continue

            self.diagnostics.append(
                DiagnosticRecord(
                    level=status.level,
                    message=status.message,
                    values={
                        value.key: value.value
                        for value in status.values
                    },
                )
            )

    def wait_for_state(
        self,
        predicate: Callable[[HumanoidState], bool],
        start_index: int,
        timeout_sec: float,
    ) -> HumanoidState | None:
        deadline = time.monotonic() + timeout_sec

        while rclpy.ok() and time.monotonic() < deadline:
            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

            for message in self.states[start_index:]:
                if predicate(message):
                    return message

        return None

    def wait_for_diagnostic(
        self,
        predicate: Callable[[DiagnosticRecord], bool],
        start_index: int,
        timeout_sec: float,
    ) -> DiagnosticRecord | None:
        deadline = time.monotonic() + timeout_sec

        while rclpy.ok() and time.monotonic() < deadline:
            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

            for record in self.diagnostics[start_index:]:
                if predicate(record):
                    return record

        return None

    def call_default_service(
        self,
        service_name: str,
        timeout_sec: float,
    ) -> tuple[bool, str]:
        deadline = time.monotonic() + timeout_sec
        service_type_name = None

        while rclpy.ok() and time.monotonic() < deadline:
            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

            service_map = dict(
                self.get_service_names_and_types()
            )

            types = service_map.get(
                service_name,
                [],
            )

            if types:
                service_type_name = types[0]
                break

        if service_type_name is None:
            return False, "service type was not discovered"

        try:
            service_type = get_service(
                service_type_name
            )
        except (
            AttributeError,
            ImportError,
            ValueError,
        ) as error:
            return False, f"service import failed: {error}"

        client = self.create_client(
            service_type,
            service_name,
        )

        if not client.wait_for_service(
            timeout_sec=timeout_sec
        ):
            self.destroy_client(client)
            return False, "service did not become ready"

        future = client.call_async(
            service_type.Request()
        )

        deadline = time.monotonic() + timeout_sec

        while (
            rclpy.ok()
            and not future.done()
            and time.monotonic() < deadline
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

        if not future.done():
            self.destroy_client(client)
            return False, "service call timed out"

        exception = future.exception()

        self.destroy_client(client)

        if exception is not None:
            return False, f"service call failed: {exception}"

        return True, f"called as {service_type_name}"


def run_command(
    command: list[str],
) -> tuple[bool, str]:
    """Run one bounded ROS command."""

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

    output = completed.stdout.replace("\r", "")

    output = re.sub(
        r"\x1B\[[0-?]*[ -/]*[@-~]",
        "",
        output,
    ).strip()

    return completed.returncode == 0, output


def controller_states() -> dict[str, str]:
    """Read ros2_control lifecycle states."""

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

        if state not in {
            "active",
            "inactive",
            "unconfigured",
            "finalized",
        }:
            continue

        states[fields[0]] = state

    return states


def wait_for_controller_state(
    controller: str,
    expected: str,
) -> bool:
    """Wait for a requested controller state."""

    deadline = (
        time.monotonic()
        + CONTROLLER_TIMEOUT_SEC
    )

    while time.monotonic() < deadline:
        if controller_states().get(controller) == expected:
            return True

        time.sleep(0.2)

    return False


def switch_controller(
    controller: str,
    activate: bool,
) -> tuple[bool, str]:
    """Activate or deactivate one controller."""

    expected = "active" if activate else "inactive"

    if controller_states().get(controller) == expected:
        return True, f"already {expected}"

    operation = "--activate" if activate else "--deactivate"

    passed, output = run_command(
        [
            "ros2",
            "control",
            "switch_controllers",
            operation,
            controller,
            "--strict",
        ]
    )

    if not passed:
        return False, f"switch command failed: {output}"

    if not wait_for_controller_state(
        controller,
        expected,
    ):
        return False, f"did not reach {expected}"

    return True, f"reached {expected}"


def diagnostic_true(
    record: DiagnosticRecord,
    key: str,
) -> bool:
    return record.values.get(key) == "true"


def main() -> None:
    """Execute all runtime resilience phases."""

    configuration = load_and_validate_configuration(
        Path(
            get_package_share_directory(
                "humanoid_state_processing"
            )
        )
        / "config"
        / "state_aggregator.yaml"
    )

    max_joint_age = float(
        configuration.parameters[
            "max_joint_age_sec"
        ]
    )

    max_imu_age = float(
        configuration.parameters[
            "max_imu_age_sec"
        ]
    )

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
    observer = ResilienceObserver()

    baseline_sequence = -1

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

        state_index = len(observer.states)
        diagnostic_index = len(observer.diagnostics)

        baseline_state = observer.wait_for_state(
            lambda message: (
                message.joint_state_valid
                and message.imu_valid
                and message.synchronized
            ),
            state_index,
            STATE_TIMEOUT_SEC,
        )

        baseline_diagnostic = observer.wait_for_diagnostic(
            lambda record: (
                record.level == DiagnosticStatus.OK
                and diagnostic_true(record, "joint_valid")
                and diagnostic_true(record, "imu_valid")
                and diagnostic_true(record, "synchronized")
            ),
            diagnostic_index,
            DIAGNOSTIC_TIMEOUT_SEC,
        )

        report(
            baseline_state is not None,
            "healthy synchronized baseline state is available",
        )

        report(
            baseline_diagnostic is not None,
            "healthy baseline diagnostics report OK",
        )

        if baseline_state is None:
            raise RuntimeError(
                "healthy baseline was not established"
            )

        baseline_sequence = int(
            baseline_state.sequence
        )

        state_index = len(observer.states)
        diagnostic_index = len(observer.diagnostics)

        switched, detail = switch_controller(
            JOINT_CONTROLLER,
            activate=False,
        )

        report(
            switched,
            f"JointState source deactivated: {detail}",
        )

        joint_lost = observer.wait_for_state(
            lambda message: (
                not message.joint_state_valid
                and message.imu_valid
                and not message.synchronized
            ),
            state_index,
            max(
                STATE_TIMEOUT_SEC,
                max_joint_age + 3.0,
            ),
        )

        joint_warning = observer.wait_for_diagnostic(
            lambda record: (
                record.level == DiagnosticStatus.WARN
                and not diagnostic_true(record, "joint_valid")
                and diagnostic_true(record, "imu_valid")
                and not diagnostic_true(record, "synchronized")
            ),
            diagnostic_index,
            DIAGNOSTIC_TIMEOUT_SEC,
        )

        report(
            joint_lost is not None,
            "JointState loss invalidates only the joint source",
        )

        report(
            joint_warning is not None,
            "JointState loss produces WARN diagnostics",
        )

        state_index = len(observer.states)
        diagnostic_index = len(observer.diagnostics)

        switched, detail = switch_controller(
            JOINT_CONTROLLER,
            activate=True,
        )

        report(
            switched,
            f"JointState source reactivated: {detail}",
        )

        joint_recovered = observer.wait_for_state(
            lambda message: (
                message.joint_state_valid
                and message.imu_valid
                and message.synchronized
            ),
            state_index,
            STATE_TIMEOUT_SEC,
        )

        joint_ok = observer.wait_for_diagnostic(
            lambda record: (
                record.level == DiagnosticStatus.OK
                and diagnostic_true(record, "synchronized")
            ),
            diagnostic_index,
            DIAGNOSTIC_TIMEOUT_SEC,
        )

        report(
            joint_recovered is not None,
            "JointState source recovers without aggregator restart",
        )

        report(
            joint_ok is not None,
            "diagnostics return to OK after JointState recovery",
        )

        state_index = len(observer.states)
        diagnostic_index = len(observer.diagnostics)

        switched, detail = switch_controller(
            IMU_CONTROLLER,
            activate=False,
        )

        report(
            switched,
            f"pelvis IMU source deactivated: {detail}",
        )

        imu_lost = observer.wait_for_state(
            lambda message: (
                message.joint_state_valid
                and not message.imu_valid
                and not message.synchronized
            ),
            state_index,
            max(
                STATE_TIMEOUT_SEC,
                max_imu_age + 3.0,
            ),
        )

        imu_warning = observer.wait_for_diagnostic(
            lambda record: (
                record.level == DiagnosticStatus.WARN
                and diagnostic_true(record, "joint_valid")
                and not diagnostic_true(record, "imu_valid")
                and not diagnostic_true(record, "synchronized")
            ),
            diagnostic_index,
            DIAGNOSTIC_TIMEOUT_SEC,
        )

        report(
            imu_lost is not None,
            "IMU loss invalidates only the IMU source",
        )

        report(
            imu_warning is not None,
            "IMU loss produces WARN diagnostics",
        )

        state_index = len(observer.states)
        diagnostic_index = len(observer.diagnostics)

        switched, detail = switch_controller(
            IMU_CONTROLLER,
            activate=True,
        )

        report(
            switched,
            f"pelvis IMU source reactivated: {detail}",
        )

        imu_recovered = observer.wait_for_state(
            lambda message: (
                message.joint_state_valid
                and message.imu_valid
                and message.synchronized
            ),
            state_index,
            STATE_TIMEOUT_SEC,
        )

        imu_ok = observer.wait_for_diagnostic(
            lambda record: (
                record.level == DiagnosticStatus.OK
                and diagnostic_true(record, "synchronized")
            ),
            diagnostic_index,
            DIAGNOSTIC_TIMEOUT_SEC,
        )

        report(
            imu_recovered is not None,
            "IMU source recovers without aggregator restart",
        )

        report(
            imu_ok is not None,
            "diagnostics return to OK after IMU recovery",
        )

        state_index = len(observer.states)
        diagnostic_index = len(observer.diagnostics)

        joint_switched, joint_detail = switch_controller(
            JOINT_CONTROLLER,
            activate=False,
        )

        imu_switched, imu_detail = switch_controller(
            IMU_CONTROLLER,
            activate=False,
        )

        report(
            joint_switched,
            f"JointState stopped for dual-loss test: {joint_detail}",
        )

        report(
            imu_switched,
            f"IMU stopped for dual-loss test: {imu_detail}",
        )

        both_lost = observer.wait_for_state(
            lambda message: (
                not message.joint_state_valid
                and not message.imu_valid
                and not message.synchronized
            ),
            state_index,
            max(
                STATE_TIMEOUT_SEC,
                max(max_joint_age, max_imu_age) + 3.0,
            ),
        )

        both_stale = observer.wait_for_diagnostic(
            lambda record: (
                record.level == DiagnosticStatus.STALE
                and not diagnostic_true(record, "joint_valid")
                and not diagnostic_true(record, "imu_valid")
                and not diagnostic_true(record, "synchronized")
            ),
            diagnostic_index,
            DIAGNOSTIC_TIMEOUT_SEC,
        )

        report(
            both_lost is not None,
            "dual source loss invalidates both sources",
        )

        report(
            both_stale is not None,
            "dual source loss produces STALE diagnostics",
        )

        state_index = len(observer.states)

        reset_passed, reset_detail = (
            observer.call_default_service(
                RESET_SERVICE,
                SERVICE_TIMEOUT_SEC,
            )
        )

        report(
            reset_passed,
            f"reset_world completed: {reset_detail}",
        )

        stale_after_reset = observer.wait_for_state(
            lambda message: (
                not message.joint_state_valid
                and not message.imu_valid
                and not message.synchronized
            ),
            state_index,
            STATE_TIMEOUT_SEC,
        )

        report(
            stale_after_reset is not None,
            "world reset does not revive stale source records",
        )

        state_index = len(observer.states)
        diagnostic_index = len(observer.diagnostics)

        joint_switched, joint_detail = switch_controller(
            JOINT_CONTROLLER,
            activate=True,
        )

        imu_switched, imu_detail = switch_controller(
            IMU_CONTROLLER,
            activate=True,
        )

        report(
            joint_switched,
            f"JointState restarted after reset: {joint_detail}",
        )

        report(
            imu_switched,
            f"IMU restarted after reset: {imu_detail}",
        )

        final_state = observer.wait_for_state(
            lambda message: (
                message.joint_state_valid
                and message.imu_valid
                and message.synchronized
            ),
            state_index,
            STATE_TIMEOUT_SEC,
        )

        final_diagnostic = observer.wait_for_diagnostic(
            lambda record: (
                record.level == DiagnosticStatus.OK
                and diagnostic_true(record, "joint_valid")
                and diagnostic_true(record, "imu_valid")
                and diagnostic_true(record, "synchronized")
                and not diagnostic_true(
                    record,
                    "internal_error_active",
                )
            ),
            diagnostic_index,
            DIAGNOSTIC_TIMEOUT_SEC,
        )

        report(
            final_state is not None,
            "both sources recover after world reset",
        )

        report(
            final_diagnostic is not None,
            "diagnostics return to OK after recovery",
        )

        if final_state is not None:
            report(
                int(final_state.sequence)
                > baseline_sequence,
                "state sequence continues through all phases",
            )

        sequences = [
            int(message.sequence)
            for message in observer.states
        ]

        report(
            len(sequences) >= 2
            and all(
                current > previous
                for previous, current in zip(
                    sequences,
                    sequences[1:],
                )
            ),
            "all observed state sequences are strictly increasing",
        )

        final_controllers = controller_states()

        report(
            final_controllers.get(JOINT_CONTROLLER) == "active",
            "joint_state_broadcaster finishes active",
        )

        report(
            final_controllers.get(IMU_CONTROLLER) == "active",
            "pelvis_imu_broadcaster finishes active",
        )

        report(
            final_controllers.get(EFFORT_CONTROLLER) == "inactive",
            "safe_effort_controller finishes inactive",
        )

    except (
        RuntimeError,
        subprocess.SubprocessError,
    ) as error:
        report(
            False,
            f"verification aborted: {error}",
        )

    finally:
        joint_restored, joint_detail = switch_controller(
            JOINT_CONTROLLER,
            activate=True,
        )

        imu_restored, imu_detail = switch_controller(
            IMU_CONTROLLER,
            activate=True,
        )

        if not joint_restored:
            report(
                False,
                f"final JointState restoration failed: {joint_detail}",
            )

        if not imu_restored:
            report(
                False,
                f"final IMU restoration failed: {imu_detail}",
            )

        if controller_states().get(EFFORT_CONTROLLER) != "inactive":
            report(
                False,
                "safe_effort_controller did not remain inactive",
            )

        state_count = len(observer.states)
        diagnostic_count = len(observer.diagnostics)

        observer.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

    print(
        f"INFO: HumanoidState messages observed: {state_count}",
        flush=True,
    )

    print(
        f"INFO: Aggregator diagnostics observed: {diagnostic_count}",
        flush=True,
    )

    if failure_count == 0:
        print(
            "SECTION 03-01.21 RUNTIME RESILIENCE CHECK: PASS",
            flush=True,
        )
    else:
        print(
            "SECTION 03-01.21 RUNTIME RESILIENCE CHECK: STOP "
            f"({failure_count} failed checks)",
            flush=True,
        )
        raise SystemExit(1)


if __name__ == "__main__":
    main()
