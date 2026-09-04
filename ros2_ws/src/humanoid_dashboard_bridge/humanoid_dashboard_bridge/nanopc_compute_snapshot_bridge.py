"""Dashboard 02-68 NanoPC T6 compute snapshot bridge."""

from __future__ import annotations

import json
import os
from pathlib import Path

import rclpy

from rclpy.node import Node

from std_msgs.msg import String


COMPUTE_TOPIC = (
    "/dashboard_bridge/virtual/nanopc/compute"
)


OUTPUT_DIR = Path(
    "/tmp/humanoid_dashboard"
)


SNAPSHOT_PATH = (
    OUTPUT_DIR
    /
    "nanopc_compute.json"
)


def atomic_write(
    path: Path,
    payload: bytes,
):

    temporary = (
        path.with_suffix(
            path.suffix
            +
            ".tmp"
        )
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


class NanoPcComputeSnapshotBridge(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_nanopc_compute_snapshot_bridge"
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
                COMPUTE_TOPIC,
                self._callback,
                10,
            )
        )


        self.get_logger().info(
            "Dashboard 02-68 NanoPC compute snapshot bridge started"
        )

        self.get_logger().info(
            "input="
            +
            COMPUTE_TOPIC
        )

        self.get_logger().info(
            "snapshot="
            +
            str(
                SNAPSHOT_PATH
            )
        )


    def _callback(
        self,
        message: String,
    ):

        try:

            data = json.loads(
                message.data
            )

        except Exception:

            self.get_logger().warning(
                "Invalid NanoPC compute JSON"
            )

            return


        # ====================================================
        # Strict virtual contract
        # ====================================================

        if (
            data.get(
                "simulation_only"
            )
            is not True
            or
            data.get(
                "physical_nanopc"
            )
            is not False
            or
            data.get(
                "physical_output"
            )
            is not False
            or
            data.get(
                "physical_transport"
            )
            is not False
            or
            data.get(
                "host_metrics"
            )
            is not False
        ):

            self.get_logger().warning(
                "Unsafe NanoPC compute telemetry rejected"
            )

            return


        source_timestamp = float(
            data.get(
                "timestamp_unix",
                0.0,
            )
        )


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

                instant_rate = (
                    1.0
                    /
                    dt
                )


                if (
                    self._observed_rate_hz
                    is None
                ):

                    self._observed_rate_hz = (
                        instant_rate
                    )

                else:

                    self._observed_rate_hz = (
                        0.85
                        *
                        self._observed_rate_hz
                        +
                        0.15
                        *
                        instant_rate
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
            "simulation_only"
        ] = True


        data[
            "virtual_fixture"
        ] = True


        data[
            "physical_nanopc"
        ] = False


        data[
            "physical_output"
        ] = False


        data[
            "physical_transport"
        ] = False


        data[
            "host_metrics"
        ] = False


        atomic_write(
            SNAPSHOT_PATH,
            json.dumps(
                data,
                separators=(
                    ",",
                    ":",
                ),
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


    node = NanoPcComputeSnapshotBridge()


    try:

        rclpy.spin(
            node
        )

    finally:

        node.destroy_node()

        rclpy.shutdown()


if __name__ == "__main__":

    main()
