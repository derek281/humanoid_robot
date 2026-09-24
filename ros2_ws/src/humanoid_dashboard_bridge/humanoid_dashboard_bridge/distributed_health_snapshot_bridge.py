"""Canonical distributed-health Dashboard snapshot bridge."""

from __future__ import annotations

import json
import math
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


DEFAULT_HEALTH_TOPIC = (
    "/humanoid/distributed/health"
)

OUTPUT_DIR = Path(
    "/tmp/humanoid_dashboard"
)

SNAPSHOT_PATH = (
    OUTPUT_DIR
    /
    "distributed_health.json"
)


def atomic_write(
    path: Path,
    payload: bytes,
):

    temporary = Path(
        str(path)
        +
        f".tmp.{os.getpid()}"
    )

    with open(
        temporary,
        "wb",
    ) as handle:

        handle.write(
            payload
        )

    os.replace(
        temporary,
        path,
    )


class DistributedHealthSnapshotBridge(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_distributed_health_snapshot_bridge"
        )

        self.declare_parameter(
            "health_topic",
            DEFAULT_HEALTH_TOPIC,
        )

        self._health_topic = str(
            self.get_parameter(
                "health_topic"
            ).value
        )

        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        self._last_source_timestamp = None
        self._observed_rate_hz = None

        self._subscription = (
            self.create_subscription(
                String,
                self._health_topic,
                self._callback,
                10,
            )
        )

        self.get_logger().info(
            "Distributed-health snapshot bridge started"
        )

        self.get_logger().info(
            f"input={self._health_topic}"
        )

        self.get_logger().info(
            f"snapshot={SNAPSHOT_PATH}"
        )

    def _callback(
        self,
        message,
    ):

        try:

            data = json.loads(
                message.data
            )

        except (
            json.JSONDecodeError,
            TypeError,
        ):

            self.get_logger().warning(
                "Invalid distributed health JSON"
            )

            return

        if not isinstance(
            data,
            dict,
        ):

            return

        if (
            data.get(
                "schema_version"
            )
            !=
            "humanoid.distributed.health.v1"
            or
            data.get(
                "source_mode"
            )
            !=
            "canonical"
            or
            data.get(
                "physical_output"
            )
            is not False
        ):

            self.get_logger().warning(
                "Rejected distributed health contract"
            )

            return

        try:

            source_timestamp = float(
                data.get(
                    "timestamp_unix",
                    0.0,
                )
            )

        except (
            TypeError,
            ValueError,
        ):

            return

        if (
            not math.isfinite(
                source_timestamp
            )
            or
            source_timestamp <= 0.0
        ):

            return

        if (
            self._last_source_timestamp
            is not None
        ):

            dt = (
                source_timestamp
                -
                self._last_source_timestamp
            )

            if (
                0.01
                <
                dt
                <
                10.0
            ):

                rate = (
                    1.0 / dt
                )

                if (
                    self._observed_rate_hz
                    is None
                ):

                    self._observed_rate_hz = (
                        rate
                    )

                else:

                    self._observed_rate_hz = (
                        0.85
                        *
                        self._observed_rate_hz
                        +
                        0.15
                        *
                        rate
                    )

        self._last_source_timestamp = (
            source_timestamp
        )

        data[
            "observed_rate_hz"
        ] = (
            self._observed_rate_hz
        )

        data[
            "dashboard_snapshot_received_unix"
        ] = (
            time.time()
        )

        atomic_write(
            SNAPSHOT_PATH,
            json.dumps(
                data,
                separators=(
                    ",",
                    ":",
                ),
                allow_nan=False,
            ).encode(
                "utf-8"
            ),
        )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )

    node = (
        DistributedHealthSnapshotBridge()
    )

    try:

        _safe_rclpy_spin(
            node
        )

    except KeyboardInterrupt:

        pass

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
