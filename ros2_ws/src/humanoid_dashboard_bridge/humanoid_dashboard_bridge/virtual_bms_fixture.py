"""Dashboard 02-67 virtual humanoid BMS fixture.

Dashboard 02 only.

No physical I2C bus is opened.
No physical BMS is accessed.
No physical battery command is generated.

Publishes:
    /dashboard_bridge/virtual/bms/battery
        sensor_msgs/msg/BatteryState

    /dashboard_bridge/virtual/bms/status
        std_msgs/msg/String JSON
"""

from __future__ import annotations

import json
import math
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
    "/dashboard_bridge/virtual/bms/battery"
)

STATUS_TOPIC = (
    "/dashboard_bridge/virtual/bms/status"
)


MODEL = (
    "Humanoid Virtual BMS"
)

CHEMISTRY = (
    "Li-ion"
)

PACK_NOMINAL_VOLTAGE = 50.4

PUBLISH_RATE_HZ = 10.0


class VirtualBmsFixture(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "dashboard_virtual_bms_fixture"
        )


        self._start_monotonic = (
            time.monotonic()
        )

        self._sequence = 0


        self._battery_pub = (
            self.create_publisher(
                BatteryState,
                BATTERY_TOPIC,
                10,
            )
        )


        self._status_pub = (
            self.create_publisher(
                String,
                STATUS_TOPIC,
                10,
            )
        )


        self._timer = (
            self.create_timer(
                1.0
                /
                PUBLISH_RATE_HZ,
                self._publish,
            )
        )


        self.get_logger().info(
            "Dashboard 02-67 virtual BMS fixture started"
        )

        self.get_logger().info(
            "battery_topic="
            +
            BATTERY_TOPIC
        )

        self.get_logger().info(
            "status_topic="
            +
            STATUS_TOPIC
        )

        self.get_logger().info(
            "simulation_only=true"
        )

        self.get_logger().info(
            "physical_bms=false"
        )

        self.get_logger().info(
            "physical_i2c=false"
        )

        self.get_logger().info(
            "physical_output=false"
        )

        self.get_logger().info(
            "physical_transport=false"
        )


    def _virtual_values(
        self,
    ):

        t = (
            time.monotonic()
            -
            self._start_monotonic
        )


        # ====================================================
        # Small deterministic variation around nominal values.
        #
        # SOC decreases extremely slowly so the dashboard looks
        # alive without quickly draining during development.
        # ====================================================

        soc = (
            0.78
            -
            min(
                0.03,
                t
                /
                36000.0,
            )
        )


        voltage = (
            PACK_NOMINAL_VOLTAGE
            -
            (
                0.7
                *
                (
                    0.78
                    -
                    soc
                )
            )
            +
            0.12
            *
            math.sin(
                0.10
                *
                t
            )
        )


        current = (
            -5.0
            +
            0.35
            *
            math.sin(
                0.35
                *
                t
            )
        )


        temperature = (
            30.0
            +
            0.8
            *
            math.sin(
                0.04
                *
                t
            )
        )


        power = (
            voltage
            *
            current
        )


        return (
            soc,
            voltage,
            current,
            temperature,
            power,
        )


    def _publish(
        self,
    ):

        (
            soc,
            voltage,
            current,
            temperature,
            power,
        ) = self._virtual_values()


        self._sequence += 1


        # ====================================================
        # sensor_msgs/BatteryState
        # ====================================================

        message = BatteryState()


        message.header.stamp = (
            self.get_clock()
            .now()
            .to_msg()
        )


        message.header.frame_id = (
            "battery_pack"
        )


        message.voltage = float(
            voltage
        )


        message.temperature = float(
            temperature
        )


        message.current = float(
            current
        )


        message.charge = float(
            "nan"
        )


        message.capacity = float(
            "nan"
        )


        message.design_capacity = float(
            "nan"
        )


        message.percentage = float(
            soc
        )


        message.power_supply_status = (
            BatteryState.POWER_SUPPLY_STATUS_DISCHARGING
        )


        message.power_supply_health = (
            BatteryState.POWER_SUPPLY_HEALTH_GOOD
        )


        message.power_supply_technology = (
            BatteryState.POWER_SUPPLY_TECHNOLOGY_LION
        )


        message.present = True


        message.location = (
            "humanoid_battery_pack"
        )


        message.serial_number = (
            "VIRTUAL-BMS-02-67"
        )


        self._battery_pub.publish(
            message
        )


        # ====================================================
        # Dashboard status JSON
        # ====================================================

        status = {
            "schema_version":
                "humanoid.dashboard.virtual-bms-status.v1",

            "timestamp_unix":
                time.time(),

            "sequence":
                self._sequence,

            "online":
                True,

            "model":
                MODEL,

            "chemistry":
                CHEMISTRY,

            "frame_id":
                "battery_pack",

            "voltage_v":
                voltage,

            "current_a":
                current,

            "power_w":
                power,

            "soc":
                soc,

            "percentage":
                soc
                *
                100.0,

            "temperature_c":
                temperature,

            "state":
                "DISCHARGING",

            "health":
                "GOOD",

            "present":
                True,

            "configured_rate_hz":
                PUBLISH_RATE_HZ,

            "simulation_only":
                True,

            "virtual_fixture":
                True,

            "physical_bms":
                False,

            "physical_i2c":
                False,

            "physical_output":
                False,

            "physical_transport":
                False,
        }


        status_message = String()


        status_message.data = json.dumps(
            status,
            separators=(
                ",",
                ":",
            ),
        )


        self._status_pub.publish(
            status_message
        )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node = VirtualBmsFixture()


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
