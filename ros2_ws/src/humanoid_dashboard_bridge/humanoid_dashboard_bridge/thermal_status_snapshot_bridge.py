"""Dashboard thermal-safety status snapshot bridge.

Dashboard observation only.

Input:
    /humanoid/safety/thermal_status

Output:
    /tmp/humanoid_dashboard/thermal_status.json

This bridge creates no commands, activates no controllers,
and has no connection to the position trajectory safety gate.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import time

import rclpy
from rclpy.executors import ExternalShutdownException


def _safe_rclpy_spin(*args, **kwargs):
    """
    Spin until normal ROS shutdown.

    Ctrl+C may invalidate the rclpy context before spin()
    returns.  That is a normal shutdown condition and must
    not be printed as a traceback.
    """
    try:
        return rclpy.spin(
            *args,
            **kwargs,
        )

    except (
        KeyboardInterrupt,
        ExternalShutdownException,
    ):
        return None

from rclpy.node import Node
from std_msgs.msg import String


THERMAL_TOPIC = "/humanoid/safety/thermal_status"

OUTPUT_DIR = Path(
    "/tmp/humanoid_dashboard"
)

SNAPSHOT_PATH = (
    OUTPUT_DIR
    /
    "thermal_status.json"
)


def atomic_write(
    path: Path,
    payload: bytes,
) -> None:

    temporary = path.with_suffix(
        path.suffix + ".tmp"
    )

    with open(
        temporary,
        "wb",
    ) as handle:
        handle.write(payload)

    os.replace(
        temporary,
        path,
    )


class ThermalStatusSnapshotBridge(Node):

    def __init__(self):

        super().__init__(
            "dashboard_thermal_status_snapshot_bridge"
        )

        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        self._subscription = self.create_subscription(
            String,
            THERMAL_TOPIC,
            self._callback,
            10,
        )

        self.get_logger().info(
            "Dashboard thermal status snapshot bridge started"
        )

        self.get_logger().info(
            f"input={THERMAL_TOPIC}"
        )

        self.get_logger().info(
            f"snapshot={SNAPSHOT_PATH}"
        )

        self.get_logger().info(
            "dashboard_only=true; "
            "trajectory_gate_integration=false; "
            "controller_activation=false"
        )

    def _callback(
        self,
        message: String,
    ) -> None:

        try:
            data = json.loads(
                message.data
            )

        except Exception:
            self.get_logger().warning(
                "Invalid thermal safety JSON"
            )
            return

        if not isinstance(data, dict):
            self.get_logger().warning(
                "Thermal safety payload is not an object"
            )
            return

        # The dashboard accepts this stream only while the
        # thermal checker remains a passive observer.
        if (
            data.get("passive_observer") is not True
            or
            data.get("command_output_created") is not False
            or
            data.get("controller_activation_requested") is not False
        ):
            self.get_logger().warning(
                "Rejected non-passive thermal safety status"
            )
            return

        snapshot = dict(data)

        snapshot[
            "dashboard_received_timestamp_unix"
        ] = time.time()

        snapshot[
            "dashboard_only"
        ] = True

        snapshot[
            "trajectory_gate_integration"
        ] = False

        snapshot[
            "controller_activation"
        ] = False

        snapshot[
            "physical_output_control"
        ] = False

        atomic_write(
            SNAPSHOT_PATH,
            json.dumps(
                snapshot,
                separators=(",", ":"),
            ).encode("utf-8"),
        )


def main(args=None):

    rclpy.init(args=args)

    node = ThermalStatusSnapshotBridge()

    try:
        _safe_rclpy_spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
