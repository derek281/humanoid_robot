"""Capture the healthy pre-restart Layer 03-01 runtime state."""

import json
import time

from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus
from humanoid_control_msgs.msg import HumanoidState
from rosgraph_msgs.msg import Clock
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data


MINIMUM_BASELINE_CLOCK_NANOSECONDS = 30_000_000_000


class BaselineCapture(Node):
    """Capture clock, state sequence, epoch, and reset count."""

    def __init__(self) -> None:
        super().__init__(
            "layer_03_01_21_baseline_capture"
        )

        self.clock_nanoseconds = None
        self.sequence = None
        self.epoch_id = None
        self.reset_count = None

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

    def _on_diagnostics(
        self,
        message: DiagnosticArray,
    ) -> None:
        for status in message.status:
            if (
                status.name != "humanoid_state_aggregator"
                or status.level != DiagnosticStatus.OK
            ):
                continue

            values = {
                item.key: item.value
                for item in status.values
            }

            if values.get("synchronized") != "true":
                continue

            self.epoch_id = int(
                values["epoch_id"]
            )

            self.reset_count = int(
                values["reset_count"]
            )


rclpy.init()
node = BaselineCapture()

deadline = time.monotonic() + 12.0

while (
    rclpy.ok()
    and time.monotonic() < deadline
    and (
        node.clock_nanoseconds is None
        or node.clock_nanoseconds
        < MINIMUM_BASELINE_CLOCK_NANOSECONDS
        or node.sequence is None
        or node.epoch_id is None
        or node.reset_count is None
    )
):
    rclpy.spin_once(
        node,
        timeout_sec=0.1,
    )

complete = (
    node.clock_nanoseconds is not None
    and node.clock_nanoseconds
    >= MINIMUM_BASELINE_CLOCK_NANOSECONDS
    and node.sequence is not None
    and node.epoch_id is not None
    and node.reset_count is not None
)

if complete:
    print(
        json.dumps(
            {
                "clock_nanoseconds": node.clock_nanoseconds,
                "sequence": node.sequence,
                "epoch_id": node.epoch_id,
                "reset_count": node.reset_count,
            },
            sort_keys=True,
        )
    )
else:
    print(
        json.dumps(
            {
                "error": "healthy baseline was not captured",
            }
        )
    )

node.destroy_node()
rclpy.shutdown()

if not complete:
    raise SystemExit(1)
