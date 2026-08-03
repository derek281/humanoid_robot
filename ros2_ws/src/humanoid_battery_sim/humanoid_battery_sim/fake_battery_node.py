#!/usr/bin/env python3

import math

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import BatteryState


class FakeBatteryNode(Node):
    """Publish configurable fake BatteryState telemetry."""

    def __init__(self) -> None:
        super().__init__('fake_battery_node')

        self.declare_parameter('output_topic', '/battery/status')
        self.declare_parameter('publish_rate_hz', 5.0)
        self.declare_parameter('publish_enabled', True)

        self.declare_parameter('voltage_v', 48.1)
        self.declare_parameter('current_a', -3.5)
        self.declare_parameter('percentage', 0.75)
        self.declare_parameter('temperature_c', 30.0)

        self.declare_parameter(
            'power_supply_status',
            BatteryState.POWER_SUPPLY_STATUS_DISCHARGING,
        )
        self.declare_parameter(
            'power_supply_health',
            BatteryState.POWER_SUPPLY_HEALTH_GOOD,
        )
        self.declare_parameter(
            'power_supply_technology',
            BatteryState.POWER_SUPPLY_TECHNOLOGY_LION,
        )

        self.declare_parameter('present', True)
        self.declare_parameter('frame_id', 'battery_link')
        self.declare_parameter('location', 'torso_battery_bay')
        self.declare_parameter('serial_number', 'FAKE-BATTERY-001')

        output_topic = str(
            self.get_parameter('output_topic').value
        )
        publish_rate_hz = float(
            self.get_parameter('publish_rate_hz').value
        )

        if publish_rate_hz <= 0.0:
            raise ValueError(
                'publish_rate_hz must be greater than zero'
            )

        self.publisher = self.create_publisher(
            BatteryState,
            output_topic,
            10,
        )

        self.timer = self.create_timer(
            1.0 / publish_rate_hz,
            self.publish_battery_state,
        )

        self.get_logger().info(
            f'Fake battery publisher ready: '
            f'{output_topic} at {publish_rate_hz:.1f} Hz'
        )

    def publish_battery_state(self) -> None:
        publish_enabled = bool(
            self.get_parameter('publish_enabled').value
        )

        if not publish_enabled:
            return

        msg = BatteryState()

        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = str(
            self.get_parameter('frame_id').value
        )

        msg.voltage = float(
            self.get_parameter('voltage_v').value
        )
        msg.current = float(
            self.get_parameter('current_a').value
        )
        msg.percentage = float(
            self.get_parameter('percentage').value
        )
        msg.temperature = float(
            self.get_parameter('temperature_c').value
        )

        # These values are unavailable in this simple fake source.
        msg.charge = math.nan
        msg.capacity = math.nan
        msg.design_capacity = math.nan

        msg.power_supply_status = int(
            self.get_parameter(
                'power_supply_status'
            ).value
        )
        msg.power_supply_health = int(
            self.get_parameter(
                'power_supply_health'
            ).value
        )
        msg.power_supply_technology = int(
            self.get_parameter(
                'power_supply_technology'
            ).value
        )

        msg.present = bool(
            self.get_parameter('present').value
        )

        msg.location = str(
            self.get_parameter('location').value
        )
        msg.serial_number = str(
            self.get_parameter('serial_number').value
        )

        self.publisher.publish(msg)


def main(args=None) -> None:
    rclpy.init(args=args)

    node = FakeBatteryNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
