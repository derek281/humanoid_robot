"""Dashboard BMS snapshot bridge for NanoPC /battery/status."""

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

from sensor_msgs.msg import BatteryState
from std_msgs.msg import String


BATTERY_TOPIC = (
    "/battery/status"
)

STATUS_TOPIC = (
    "/dashboard_bridge/virtual/bms/status"
)


OUTPUT_DIR = Path(
    "/tmp/humanoid_dashboard"
)


SNAPSHOT_PATH = (
    OUTPUT_DIR
    /
    "bms_telemetry.json"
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


    # Dashboard telemetry lives under /tmp and is transient.
    #
    # Keep atomic replacement so readers never observe a
    # partially written JSON document, but deliberately avoid
    # fsync() here. A synchronous disk flush on every 10 Hz
    # snapshot can block the single-threaded ROS executor and
    # reduce subscription throughput.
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


class BmsSnapshotBridge(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_bms_snapshot_bridge"
        )


        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )


        self._battery = None

        self._status = {}

        # Source timestamp is taken from BatteryState.header.stamp.
        #
        # Do not estimate sensor rate from callback execution time:
        # DDS/rclpy may deliver queued callbacks in short bursts.
        self._last_battery_source_stamp = None

        self._observed_rate_hz = None


        self._battery_sub = (
            self.create_subscription(
                BatteryState,
                BATTERY_TOPIC,
                self._battery_callback,
                10,
            )
        )


        self._status_sub = (
            self.create_subscription(
                String,
                STATUS_TOPIC,
                self._status_callback,
                10,
            )
        )


        self._snapshot_timer = (
            self.create_timer(
                0.10,
                self._write_snapshot,
            )
        )


        self.get_logger().info(
            "Dashboard 02-67 BMS snapshot bridge started"
        )

        self.get_logger().info(
            "battery_input="
            +
            BATTERY_TOPIC
        )

        self.get_logger().info(
            "snapshot_output="
            +
            str(
                SNAPSHOT_PATH
            )
        )


    def _battery_callback(
        self,
        message: BatteryState,
    ):

        # ====================================================
        # Measure source rate from the ROS message timestamp.
        #
        # This represents the actual publisher period and is
        # immune to DDS / executor callback batching.
        # ====================================================

        source_stamp = (
            float(
                message.header.stamp.sec
            )
            +
            float(
                message.header.stamp.nanosec
            )
            *
            1.0e-9
        )


        if (
            self._last_battery_source_stamp
            is not None
        ):

            dt = (
                source_stamp
                -
                self._last_battery_source_stamp
            )


            # Reject duplicates, backwards timestamps and
            # unrealistic timestamp jumps.
            if (
                0.001
                <
                dt
                <
                5.0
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
                        0.90
                        *
                        self._observed_rate_hz
                        +
                        0.10
                        *
                        instant_rate
                    )


        self._last_battery_source_stamp = (
            source_stamp
        )


        self._battery = {
            "frame_id":
                message.header.frame_id,

            "voltage_v":
                float(
                    message.voltage
                ),

            "current_a":
                float(
                    message.current
                ),

            "temperature_c":
                float(
                    message.temperature
                ),

            "soc":
                float(
                    message.percentage
                ),

            "percentage":
                float(
                    message.percentage
                )
                *
                100.0,

            "present":
                bool(
                    message.present
                ),

            "location":
                message.location,

            "serial_number":
                message.serial_number,

            "power_supply_status":
                int(
                    message.power_supply_status
                ),

            "power_supply_health":
                int(
                    message.power_supply_health
                ),

            "power_supply_technology":
                int(
                    message.power_supply_technology
                ),
        }


    def _status_callback(
        self,
        message: String,
    ):

        try:

            self._status = json.loads(
                message.data
            )

        except Exception:

            self._status = {}


    def _write_snapshot(
        self,
    ):

        if self._battery is None:

            return


        data = dict(
            self._status
        )


        data.update(
            self._battery
        )


        data[
            "timestamp_unix"
        ] = time.time()


        data[
            "observed_rate_hz"
        ] = (
            self._observed_rate_hz
        )


        data[
            "power_w"
        ] = (
            float(
                data.get(
                    "voltage_v",
                    0.0,
                )
            )
            *
            float(
                data.get(
                    "current_a",
                    0.0,
                )
            )
        )


        data[
            "simulation_only"
        ] = True


        data[
            "virtual_fixture"
        ] = True


        data[
            "physical_bms"
        ] = False


        data[
            "physical_i2c"
        ] = False


        data[
            "physical_output"
        ] = False


        data[
            "physical_transport"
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


    node = BmsSnapshotBridge()


    try:

        _safe_rclpy_spin(
            node
        )

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":

    main()
