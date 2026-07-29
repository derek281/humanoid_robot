"""Verify an actual ROS-time rollback after MuJoCo process restart."""

import json
from pathlib import Path
import time

from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus
from humanoid_control_msgs.msg import HumanoidState
from rosgraph_msgs.msg import Clock
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data


BASELINE_FILE = Path(
    "/tmp/layer_03_01_21_baseline.json"
)


class ClockRestartVerifier(Node):
    """Observe post-restart clock, diagnostics, and synchronized state."""

    def __init__(self) -> None:
        super().__init__(
            "layer_03_01_21_clock_restart_verifier"
        )

        self.clock_nanoseconds = None
        self.sequence = None
        self.epoch_id = None
        self.reset_count = None
        self.synchronized = False

        self.create_subscription(
            Clock,
            "/clock",
            self._on_clock,
            qos_profile_sensor_data,
        )

        self.create_subscription(
            HumanoidState,
            "/humanoid/state/synchronized",
            self._on_state,
            20,
        )

        self.create_subscription(
            DiagnosticArray,
            "/diagnostics",
            self._on_diagnostics,
            20,
        )

    def _on_clock(self, message: Clock) -> None:
        self.clock_nanoseconds = (
            int(message.clock.sec) * 1_000_000_000
            + int(message.clock.nanosec)
        )

    def _on_state(self, message: HumanoidState) -> None:
        if (
            message.joint_state_valid
            and message.imu_valid
            and message.synchronized
        ):
            self.sequence = int(message.sequence)
            self.synchronized = True

    def _on_diagnostics(
        self,
        message: DiagnosticArray,
    ) -> None:
        for status in message.status:
            if status.name != "humanoid_state_aggregator":
                continue

            values = {
                item.key: item.value
                for item in status.values
            }

            self.epoch_id = int(
                values.get("epoch_id", "-1")
            )

            self.reset_count = int(
                values.get("reset_count", "-1")
            )


baseline = json.loads(
    BASELINE_FILE.read_text(
        encoding="utf-8"
    )
)

required_baseline_keys = {
    "clock_nanoseconds",
    "sequence",
    "epoch_id",
    "reset_count",
}

missing_baseline_keys = sorted(
    required_baseline_keys - set(baseline)
)

if missing_baseline_keys:
    print(
        "STOP: Baseline file is invalid; missing keys: "
        f"{missing_baseline_keys}"
    )
    raise SystemExit(1)

rclpy.init()
node = ClockRestartVerifier()

deadline = time.monotonic() + 20.0

while rclpy.ok() and time.monotonic() < deadline:
    rclpy.spin_once(
        node,
        timeout_sec=0.1,
    )

    if (
        node.clock_nanoseconds is not None
        and node.clock_nanoseconds
        < baseline["clock_nanoseconds"]
        and node.epoch_id is not None
        and node.epoch_id
        > baseline["epoch_id"]
        and node.reset_count is not None
        and node.reset_count
        > baseline["reset_count"]
        and node.sequence is not None
        and node.sequence
        > baseline["sequence"]
        and node.synchronized
    ):
        break

checks = [
    (
        node.clock_nanoseconds is not None
        and node.clock_nanoseconds
        < baseline["clock_nanoseconds"],
        "MuJoCo restart moved /clock backward",
    ),
    (
        node.epoch_id is not None
        and node.epoch_id
        > baseline["epoch_id"],
        "aggregator epoch advanced",
    ),
    (
        node.reset_count is not None
        and node.reset_count
        > baseline["reset_count"],
        "aggregator reset count advanced",
    ),
    (
        node.sequence is not None
        and node.sequence
        > baseline["sequence"],
        "state sequence continued across restart",
    ),
    (
        node.synchronized,
        "aggregator automatically recovered synchronization",
    ),
]

failure_count = 0

for passed, description in checks:
    if passed:
        print(f"PASS: {description}")
    else:
        print(f"STOP: {description}")
        failure_count += 1

node.destroy_node()
rclpy.shutdown()

if failure_count == 0:
    print(
        "SECTION 03-01.21 CLOCK RESTART CHECK: PASS"
    )
else:
    print(
        "SECTION 03-01.21 CLOCK RESTART CHECK: STOP "
        f"({failure_count} failed checks)"
    )

    raise SystemExit(1)
