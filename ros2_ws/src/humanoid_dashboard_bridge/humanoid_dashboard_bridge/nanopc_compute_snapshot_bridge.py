"""NanoPC T6 compute telemetry -> Dashboard snapshot bridge."""

from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path
from typing import Any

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


CANONICAL_TOPIC = (
    "/humanoid/compute/nanopc"
)

VIRTUAL_TOPIC = (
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
) -> None:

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


def finite_number(
    value: Any,
) -> float | None:

    try:
        number = float(value)

    except (
        TypeError,
        ValueError,
    ):
        return None

    if not math.isfinite(number):
        return None

    return number


class NanoPcComputeSnapshotBridge(Node):

    def __init__(
        self,
    ) -> None:

        super().__init__(
            "dashboard_nanopc_compute_snapshot_bridge"
        )

        self.declare_parameter(
            "source_mode",
            "canonical",
        )

        self.declare_parameter(
            "input_topic",
            "",
        )

        self._source_mode = str(
            self.get_parameter(
                "source_mode"
            ).value
        ).strip().lower()

        if self._source_mode not in (
            "canonical",
            "virtual",
        ):
            raise RuntimeError(
                "source_mode must be "
                "'canonical' or 'virtual'"
            )

        configured_topic = str(
            self.get_parameter(
                "input_topic"
            ).value
        ).strip()

        if configured_topic:
            self._input_topic = (
                configured_topic
            )

        elif self._source_mode == "virtual":
            self._input_topic = (
                VIRTUAL_TOPIC
            )

        else:
            self._input_topic = (
                CANONICAL_TOPIC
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
                self._input_topic,
                self._callback,
                10,
            )
        )

        self.get_logger().info(
            "NanoPC compute snapshot bridge started"
        )

        self.get_logger().info(
            f"source_mode={self._source_mode}"
        )

        self.get_logger().info(
            f"input={self._input_topic}"
        )

        self.get_logger().info(
            f"snapshot={SNAPSHOT_PATH}"
        )

    def _validate_virtual(
        self,
        data: dict,
    ) -> bool:

        return (
            data.get(
                "schema_version"
            )
            ==
            "humanoid.dashboard.virtual-nanopc-compute.v1"

            and
            data.get(
                "simulation_only"
            )
            is True

            and
            data.get(
                "virtual_fixture"
            )
            is True

            and
            data.get(
                "physical_nanopc"
            )
            is False

            and
            data.get(
                "physical_output"
            )
            is False

            and
            data.get(
                "physical_transport"
            )
            is False

            and
            data.get(
                "host_metrics"
            )
            is False
        )

    def _validate_canonical(
        self,
        data: dict,
    ) -> bool:

        if (
            data.get(
                "schema_version"
            )
            !=
            "humanoid.compute.nanopc.v1"
        ):
            return False

        if (
            data.get(
                "target"
            )
            !=
            "NanoPC T6"
        ):
            return False

        if (
            data.get(
                "virtual_fixture"
            )
            is not False
        ):
            return False

        if (
            data.get(
                "host_metrics"
            )
            is not True
        ):
            return False

        # Compute monitoring must never have actuator output.
        if (
            data.get(
                "physical_output"
            )
            is not False
        ):
            return False

        simulation_only = data.get(
            "simulation_only"
        )

        physical_nanopc = data.get(
            "physical_nanopc"
        )

        physical_transport = data.get(
            "physical_transport"
        )

        # Development / WSL qualification state.
        development_state = (
            simulation_only is True
            and
            physical_nanopc is False
            and
            physical_transport is False
        )

        # Future physical NanoPC T6 state.
        physical_state = (
            simulation_only is False
            and
            physical_nanopc is True
            and
            physical_transport is True
        )

        return (
            development_state
            or
            physical_state
        )

    def _validate(
        self,
        data: dict,
    ) -> bool:

        if self._source_mode == "virtual":
            return self._validate_virtual(
                data
            )

        return self._validate_canonical(
            data
        )

    def _callback(
        self,
        message: String,
    ) -> None:

        try:
            data = json.loads(
                message.data
            )

        except (
            json.JSONDecodeError,
            TypeError,
        ):

            self.get_logger().warning(
                "Invalid NanoPC compute JSON"
            )

            return

        if not isinstance(
            data,
            dict,
        ):
            self.get_logger().warning(
                "NanoPC telemetry is not an object"
            )

            return

        if not self._validate(
            data
        ):
            self.get_logger().warning(
                "NanoPC compute telemetry "
                "rejected by source contract"
            )

            return

        source_timestamp = finite_number(
            data.get(
                "timestamp_unix"
            )
        )

        if (
            source_timestamp is None
            or
            source_timestamp <= 0.0
        ):
            self.get_logger().warning(
                "NanoPC telemetry has "
                "invalid timestamp"
            )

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
            "dashboard_source_mode"
        ] = (
            self._source_mode
        )

        data[
            "dashboard_input_topic"
        ] = (
            self._input_topic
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
) -> None:

    rclpy.init(
        args=args
    )

    node = (
        NanoPcComputeSnapshotBridge()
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
