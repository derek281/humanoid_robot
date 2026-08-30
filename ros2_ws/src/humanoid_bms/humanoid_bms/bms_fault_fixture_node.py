#!/usr/bin/env python3

import math

import rclpy
from rclpy.node import Node
from rcl_interfaces.msg import SetParametersResult

from sensor_msgs.msg import BatteryState


class BmsFaultFixture(Node):

    VALID_MODES = {
        'healthy',
        'invalid_voltage',
        'invalid_current',
        'battery_absent',
        'stale',
        'low_rate',
        'invalid_soc',
        'over_temperature',
    }

    def __init__(self):
        super().__init__('bms_fault_fixture')

        self.declare_parameter('mode', 'healthy')

        self.declare_parameter(
            'battery_topic',
            '/battery/status'
        )

        self.declare_parameter(
            'normal_rate_hz',
            10.0
        )

        self.declare_parameter(
            'low_rate_hz',
            1.0
        )

        self.declare_parameter(
            'voltage_v',
            50.4
        )

        self.declare_parameter(
            'current_a',
            -5.0
        )

        self.declare_parameter(
            'percentage',
            0.80
        )

        self.declare_parameter(
            'temperature_c',
            30.0
        )

        self.declare_parameter(
            'design_capacity_ah',
            30.0
        )

        self.topic = (
            self.get_parameter('battery_topic')
            .get_parameter_value()
            .string_value
        )

        self.publisher = self.create_publisher(
            BatteryState,
            self.topic,
            10
        )

        self.timer = None

        self.add_on_set_parameters_callback(
            self.parameter_callback
        )

        self.recreate_timer()

        self.get_logger().info(
            'Layer 02-11 BMS fault fixture started'
        )

        self.get_logger().info(
            f'mode={self.get_mode()}'
        )

    def get_mode(self):
        return (
            self.get_parameter('mode')
            .get_parameter_value()
            .string_value
        )

    def parameter_callback(self, params):

        requested_mode = None

        for param in params:

            if param.name == 'mode':

                if param.value not in self.VALID_MODES:
                    return SetParametersResult(
                        successful=False,
                        reason=(
                            'Invalid mode. Valid modes: '
                            + ', '.join(
                                sorted(self.VALID_MODES)
                            )
                        )
                    )

                requested_mode = str(param.value)

        if requested_mode is not None:

            self.recreate_timer(
                mode_override=requested_mode
            )

            self.get_logger().warn(
                f'Fault mode changed to: '
                f'{requested_mode}'
            )

        return SetParametersResult(
            successful=True
        )

    def recreate_timer(
        self,
        mode_override=None
    ):

        if self.timer is not None:

            self.timer.cancel()
            self.destroy_timer(self.timer)
            self.timer = None

        if mode_override is None:
            mode = self.get_mode()
        else:
            mode = mode_override

        if mode == 'stale':

            self.get_logger().warn(
                'STALE mode: stopping battery publication'
            )

            return

        if mode == 'low_rate':

            rate = float(
                self.get_parameter(
                    'low_rate_hz'
                ).value
            )

        else:

            rate = float(
                self.get_parameter(
                    'normal_rate_hz'
                ).value
            )

        if rate <= 0.0:
            rate = 1.0

        self.timer = self.create_timer(
            1.0 / rate,
            self.publish_battery
        )

    def publish_battery(self):

        mode = self.get_mode()

        msg = BatteryState()

        msg.header.stamp = (
            self.get_clock().now().to_msg()
        )

        msg.header.frame_id = 'battery_link'

        voltage = float(
            self.get_parameter(
                'voltage_v'
            ).value
        )

        current = float(
            self.get_parameter(
                'current_a'
            ).value
        )

        percentage = float(
            self.get_parameter(
                'percentage'
            ).value
        )

        temperature = float(
            self.get_parameter(
                'temperature_c'
            ).value
        )

        present = True

        if mode == 'invalid_voltage':
            voltage = float('nan')

        elif mode == 'invalid_current':
            current = float('nan')

        elif mode == 'battery_absent':
            present = False

        elif mode == 'invalid_soc':
            percentage = 1.50

        elif mode == 'over_temperature':
            temperature = 120.0

        msg.voltage = voltage
        msg.current = current
        msg.temperature = temperature

        msg.charge = float('nan')
        msg.capacity = float('nan')

        msg.design_capacity = float(
            self.get_parameter(
                'design_capacity_ah'
            ).value
        )

        msg.percentage = percentage

        if current > 0.0:
            msg.power_supply_status = (
                BatteryState.POWER_SUPPLY_STATUS_CHARGING
            )
        elif current < 0.0:
            msg.power_supply_status = (
                BatteryState.POWER_SUPPLY_STATUS_DISCHARGING
            )
        else:
            msg.power_supply_status = (
                BatteryState.POWER_SUPPLY_STATUS_NOT_CHARGING
            )

        msg.power_supply_health = (
            BatteryState.POWER_SUPPLY_HEALTH_UNKNOWN
        )

        msg.power_supply_technology = (
            BatteryState.POWER_SUPPLY_TECHNOLOGY_LION
        )

        msg.present = present

        msg.location = 'main_battery'

        self.publisher.publish(msg)


def main(args=None):

    rclpy.init(args=args)

    node = BmsFaultFixture()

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
