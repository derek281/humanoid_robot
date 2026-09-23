"""WinDev Jetson compute snapshot bridge.

Consumes the canonical Jetson compute telemetry topic:
  /humanoid/compute/jetson

Writes:
  /tmp/humanoid_dashboard/jetson_compute.json

Accepts both virtual and physical Jetson telemetry, while
preserving the no-actuator-authority safety boundary.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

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


DEFAULT_SOURCE_TOPIC = "/humanoid/compute/jetson"
DEFAULT_OUTPUT_PATH = (
    "/tmp/humanoid_dashboard/jetson_compute.json"
)


def atomic_write(
    path: Path,
    payload: bytes,
) -> None:

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary = path.with_name(
        "."
        + path.name
        + "."
        + str(os.getpid())
        + "."
        + str(time.time_ns())
        + ".tmp"
    )

    try:
        with open(
            temporary,
            "wb",
        ) as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(
            temporary,
            path,
        )

    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


class JetsonComputeSnapshotBridge(Node):

    def __init__(self) -> None:

        super().__init__(
            "dashboard_jetson_compute_snapshot_bridge"
        )

        self.declare_parameter(
            "source_topic",
            DEFAULT_SOURCE_TOPIC,
        )

        self.declare_parameter(
            "snapshot_output",
            DEFAULT_OUTPUT_PATH,
        )

        self.declare_parameter(
            "offline_timeout_sec",
            3.0,
        )

        self.source_topic = str(
            self.get_parameter(
                "source_topic"
            ).value
        )

        self.output_path = Path(
            str(
                self.get_parameter(
                    "snapshot_output"
                ).value
            )
        )

        self.offline_timeout_sec = float(
            self.get_parameter(
                "offline_timeout_sec"
            ).value
        )

        self.last_payload = None
        self.last_received_monotonic = None

        self.subscription = self.create_subscription(
            String,
            self.source_topic,
            self._callback,
            10,
        )

        self.timer = self.create_timer(
            0.5,
            self._periodic_write,
        )

        self.get_logger().info(
            "Jetson compute snapshot bridge started"
        )
        self.get_logger().info(
            f"source_topic={self.source_topic}"
        )
        self.get_logger().info(
            f"snapshot_output={self.output_path}"
        )

    def _validate(
        self,
        data: dict,
    ) -> None:

        if not isinstance(data, dict):
            raise ValueError(
                "payload must be a JSON object"
            )

        required_numeric = (
            "timestamp_unix",
            "cpu_percent",
            "gpu_percent",
            "ram_percent",
            "disk_percent",
            "cpu_temperature_c",
            "gpu_temperature_c",
        )

        for key in required_numeric:
            value = data.get(key)

            if not isinstance(
                value,
                (int, float),
            ):
                raise ValueError(
                    f"{key} must be numeric"
                )

        if data.get(
            "actuator_authority"
        ) is not False:
            raise ValueError(
                "Jetson actuator_authority must remain false"
            )

        if data.get(
            "physical_output"
        ) is not False:
            raise ValueError(
                "Jetson physical_output must remain false"
            )

        mode = str(
            data.get(
                "mode",
                "",
            )
        ).lower()

        if mode not in (
            "virtual",
            "physical",
        ):
            raise ValueError(
                "mode must be virtual or physical"
            )

        if mode == "virtual":
            if data.get(
                "simulation_only"
            ) is not True:
                raise ValueError(
                    "virtual mode requires "
                    "simulation_only=true"
                )

            if data.get(
                "physical_jetson"
            ) is not False:
                raise ValueError(
                    "virtual mode requires "
                    "physical_jetson=false"
                )

        if mode == "physical":
            if data.get(
                "simulation_only"
            ) is not False:
                raise ValueError(
                    "physical mode requires "
                    "simulation_only=false"
                )

    def _callback(
        self,
        msg: String,
    ) -> None:

        try:
            data = json.loads(
                msg.data
            )

            self._validate(
                data
            )

        except Exception as exc:
            self.get_logger().warning(
                "Rejected Jetson compute telemetry: "
                + str(exc)
            )
            return

        self.last_payload = data
        self.last_received_monotonic = (
            time.monotonic()
        )

        self._write_snapshot(
            online=True
        )

    def _periodic_write(self) -> None:

        if self.last_payload is None:
            return

        online = False

        if self.last_received_monotonic is not None:
            age = (
                time.monotonic()
                - self.last_received_monotonic
            )

            online = (
                age
                <= self.offline_timeout_sec
            )

        self._write_snapshot(
            online=online
        )

    def _write_snapshot(
        self,
        online: bool,
    ) -> None:

        if self.last_payload is None:
            return

        output = dict(
            self.last_payload
        )

        output["online"] = bool(
            online
        )

        output["source_topic"] = (
            self.source_topic
        )

        output["bridge_received_unix"] = (
            time.time()
        )

        payload = json.dumps(
            output,
            separators=(",", ":"),
        ).encode("utf-8")

        atomic_write(
            self.output_path,
            payload,
        )


def main(args=None) -> None:

    rclpy.init(args=args)

    node = JetsonComputeSnapshotBridge()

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
