"""Verify the live Layer 03-01 MuJoCo state-aggregation pipeline.

This program subscribes only to the two Layer 03-01 outputs:

- /humanoid/state/synchronized
- /diagnostics

It verifies that real MuJoCo JointState and pelvis-IMU source messages are
being validated, reordered, synchronized, and published through the completed
aggregator runtime.

The program does not publish control commands and does not read force-torque,
wrench, force-z, center-of-pressure, or simulator contact-truth topics.
"""

from __future__ import annotations

from pathlib import Path
import math
import time

from ament_index_python.packages import (
    get_package_share_directory,
)
from diagnostic_msgs.msg import (
    DiagnosticArray,
    DiagnosticStatus,
)
from humanoid_control_msgs.msg import HumanoidState
import rclpy
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)

from humanoid_state_processing.contract_loader import (
    load_and_validate_configuration,
)


STATE_TOPIC = "/humanoid/state/synchronized"
DIAGNOSTICS_TOPIC = "/diagnostics"
WAIT_TIMEOUT_SEC = 20.0
REQUIRED_SYNCHRONIZED_MESSAGES = 3


class LiveIntegrationVerifier(Node):
    """Collect synchronized states and aggregator diagnostics."""

    def __init__(self) -> None:
        """Create reliable subscriptions matching the aggregator outputs."""

        super().__init__(
            "layer_03_01_20_live_integration_verifier"
        )

        reliable_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.total_state_messages = 0
        self.synchronized_messages: list[HumanoidState] = []
        self.latest_aggregator_status = None
        self.healthy_aggregator_status = None

        self.create_subscription(
            HumanoidState,
            STATE_TOPIC,
            self._on_state,
            reliable_qos,
        )

        self.create_subscription(
            DiagnosticArray,
            DIAGNOSTICS_TOPIC,
            self._on_diagnostics,
            reliable_qos,
        )

    def _on_state(self, message: HumanoidState) -> None:
        """Collect complete synchronized output messages."""

        self.total_state_messages += 1

        if (
            message.joint_state_valid
            and message.imu_valid
            and message.synchronized
        ):
            self.synchronized_messages.append(message)

    def _on_diagnostics(
        self,
        message: DiagnosticArray,
    ) -> None:
        """Retain statuses that belong to this aggregator only."""

        for status in message.status:
            if status.name != "humanoid_state_aggregator":
                continue

            self.latest_aggregator_status = status

            values = {
                item.key: item.value
                for item in status.values
            }

            if (
                status.level == DiagnosticStatus.OK
                and values.get("synchronized") == "true"
                and values.get("joint_valid") == "true"
                and values.get("imu_valid") == "true"
            ):
                self.healthy_aggregator_status = status


def stamp_nanoseconds(stamp) -> int:
    """Convert builtin_interfaces/Time into one integer."""

    return (
        int(stamp.sec) * 1_000_000_000
        + int(stamp.nanosec)
    )


def main() -> int:
    """Run bounded live verification and print deterministic PASS/STOP lines."""

    runtime_file = (
        Path(
            get_package_share_directory(
                "humanoid_state_processing"
            )
        )
        / "config"
        / "state_aggregator.yaml"
    )

    configuration = load_and_validate_configuration(
        runtime_file
    )

    canonical_joint_order = (
        configuration.canonical_joint_order
    )

    parameters = configuration.parameters

    rclpy.init()

    node = LiveIntegrationVerifier()

    deadline = time.monotonic() + WAIT_TIMEOUT_SEC

    while (
        rclpy.ok()
        and time.monotonic() < deadline
        and (
            len(node.synchronized_messages)
            < REQUIRED_SYNCHRONIZED_MESSAGES
            or node.healthy_aggregator_status is None
        )
    ):
        rclpy.spin_once(
            node,
            timeout_sec=0.1,
        )

    synchronized_messages = list(
        node.synchronized_messages
    )

    healthy_status = node.healthy_aggregator_status

    checks: list[tuple[bool, str]] = []

    checks.append(
        (
            node.total_state_messages > 0,
            "at least one HumanoidState message was received",
        )
    )

    checks.append(
        (
            len(synchronized_messages)
            >= REQUIRED_SYNCHRONIZED_MESSAGES,
            (
                "at least three synchronized HumanoidState "
                "messages were received"
            ),
        )
    )

    if synchronized_messages:
        latest = synchronized_messages[-1]

        checks.extend(
            [
                (
                    tuple(latest.joint_names)
                    == canonical_joint_order,
                    "joint_names use the exact canonical order",
                ),
                (
                    len(latest.joint_names) == 25,
                    "joint_names contains exactly 25 entries",
                ),
                (
                    len(latest.position) == 25,
                    "position contains exactly 25 entries",
                ),
                (
                    len(latest.velocity) == 25,
                    "velocity contains exactly 25 entries",
                ),
                (
                    len(latest.effort) == 25,
                    "effort contains exactly 25 entries",
                ),
                (
                    all(
                        math.isfinite(value)
                        for value in latest.position
                    ),
                    "all synchronized joint positions are finite",
                ),
                (
                    all(
                        math.isfinite(value)
                        for value in latest.velocity
                    ),
                    "all synchronized joint velocities are finite",
                ),
                (
                    latest.header.frame_id
                    == parameters["output_frame_id"],
                    "output frame matches the validated contract",
                ),
                (
                    stamp_nanoseconds(
                        latest.joint_stamp
                    )
                    > 0,
                    "joint source stamp is nonzero",
                ),
                (
                    stamp_nanoseconds(
                        latest.imu_stamp
                    )
                    > 0,
                    "IMU source stamp is nonzero",
                ),
                (
                    math.isfinite(latest.joint_age_sec)
                    and latest.joint_age_sec >= 0.0
                    and latest.joint_age_sec
                    <= float(
                        parameters[
                            "max_joint_age_sec"
                        ]
                    ),
                    "joint source age is inside its freshness limit",
                ),
                (
                    math.isfinite(latest.imu_age_sec)
                    and latest.imu_age_sec >= 0.0
                    and latest.imu_age_sec
                    <= float(
                        parameters[
                            "max_imu_age_sec"
                        ]
                    ),
                    "IMU source age is inside its freshness limit",
                ),
                (
                    math.isfinite(latest.source_skew_sec)
                    and latest.source_skew_sec >= 0.0
                    and latest.source_skew_sec
                    <= float(
                        parameters[
                            "max_source_skew_sec"
                        ]
                    ),
                    "joint/IMU source skew is inside its limit",
                ),
                (
                    latest.joint_state_valid is True,
                    "joint_state_valid is true",
                ),
                (
                    latest.imu_valid is True,
                    "imu_valid is true",
                ),
                (
                    latest.synchronized is True,
                    "synchronized is true",
                ),
            ]
        )

        orientation = latest.pelvis_orientation

        orientation_values = (
            orientation.x,
            orientation.y,
            orientation.z,
            orientation.w,
        )

        orientation_norm = math.sqrt(
            sum(
                value * value
                for value in orientation_values
            )
        )

        checks.extend(
            [
                (
                    all(
                        math.isfinite(value)
                        for value in orientation_values
                    ),
                    "pelvis orientation is finite",
                ),
                (
                    math.isclose(
                        orientation_norm,
                        1.0,
                        rel_tol=0.0,
                        abs_tol=1.0e-6,
                    ),
                    "pelvis orientation quaternion is normalized",
                ),
            ]
        )

        if latest.effort_valid:
            checks.append(
                (
                    all(
                        math.isfinite(value)
                        for value in latest.effort
                    ),
                    "valid effort values are finite",
                )
            )
        else:
            checks.append(
                (
                    all(
                        math.isnan(value)
                        for value in latest.effort
                    ),
                    "unavailable effort is represented by NaN",
                )
            )

    if len(synchronized_messages) >= 2:
        sequences = [
            int(message.sequence)
            for message in synchronized_messages
        ]

        sequence_advances = all(
            current > previous
            for previous, current in zip(
                sequences,
                sequences[1:],
            )
        )

        checks.append(
            (
                sequence_advances,
                "synchronized-state sequence advances",
            )
        )

    checks.append(
        (
            healthy_status is not None,
            "aggregator diagnostics reached OK",
        )
    )

    if healthy_status is not None:
        status_values = {
            item.key: item.value
            for item in healthy_status.values
        }

        checks.extend(
            [
                (
                    healthy_status.hardware_id == "asimov_v1",
                    "diagnostic hardware ID is asimov_v1",
                ),
                (
                    status_values.get("synchronized") == "true",
                    "diagnostics report synchronized=true",
                ),
                (
                    status_values.get("joint_valid") == "true",
                    "diagnostics report joint_valid=true",
                ),
                (
                    status_values.get("imu_valid") == "true",
                    "diagnostics report imu_valid=true",
                ),
                (
                    status_values.get(
                        "internal_error_active"
                    )
                    == "false",
                    "diagnostics report no active internal error",
                ),
            ]
        )

    failure_count = 0

    for passed, description in checks:
        if passed:
            print(f"PASS: {description}")
        else:
            print(f"STOP: {description}")
            failure_count += 1

    print(
        "INFO: Total state messages received: "
        f"{node.total_state_messages}"
    )

    print(
        "INFO: Synchronized state messages received: "
        f"{len(synchronized_messages)}"
    )

    if node.latest_aggregator_status is not None:
        print(
            "INFO: Latest aggregator diagnostic: "
            f"level={node.latest_aggregator_status.level}, "
            f"message={node.latest_aggregator_status.message}"
        )
    else:
        print(
            "INFO: No humanoid_state_aggregator "
            "DiagnosticStatus was received"
        )

    node.destroy_node()

    if rclpy.ok():
        rclpy.shutdown()

    if failure_count == 0:
        print(
            "LAYER 03-01.20 LIVE MESSAGE CHECK: PASS"
        )
        return 0

    print(
        "LAYER 03-01.20 LIVE MESSAGE CHECK: STOP "
        f"({failure_count} failed checks)"
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
