#!/usr/bin/env python3

import math
import time
from collections import deque

import rclpy
from rclpy.node import Node

from sensor_msgs.msg import BatteryState
from std_srvs.srv import Trigger
from diagnostic_msgs.msg import (
    DiagnosticArray,
    DiagnosticStatus,
    KeyValue,
)


class BmsSupervisor(Node):

    def __init__(self):
        super().__init__('bms_supervisor')

        self.declare_parameter('battery_topic', '/battery/status')
        self.declare_parameter('diagnostics_topic', '/diagnostics')

        self.declare_parameter(
            'summary_name',
            'layer02-11/bms/summary'
        )
        self.declare_parameter(
            'communication_name',
            'layer02-11/bms/communication'
        )
        self.declare_parameter(
            'battery_name',
            'layer02-11/bms/battery'
        )
        self.declare_parameter(
            'temperature_name',
            'layer02-11/bms/temperature'
        )

        self.declare_parameter('expected_rate_hz', 10.0)
        self.declare_parameter('rate_tolerance_fraction', 0.25)
        self.declare_parameter('stale_timeout_sec', 1.0)

        self.declare_parameter('min_voltage_v', 1.0)
        self.declare_parameter('max_voltage_v', 100.0)

        self.declare_parameter('require_percentage', False)
        self.declare_parameter('require_temperature', False)

        self.declare_parameter('min_temperature_c', -40.0)
        self.declare_parameter('max_temperature_c', 100.0)

        self.battery_topic = (
            self.get_parameter('battery_topic')
            .get_parameter_value()
            .string_value
        )

        diagnostics_topic = (
            self.get_parameter('diagnostics_topic')
            .get_parameter_value()
            .string_value
        )

        self.last_msg = None
        self.last_receive_monotonic = None

        self.receive_times = deque(maxlen=50)

        self.subscription = self.create_subscription(
            BatteryState,
            self.battery_topic,
            self.battery_callback,
            10,
        )

        self.diag_pub = self.create_publisher(
            DiagnosticArray,
            diagnostics_topic,
            10,
        )

        self.timer = self.create_timer(
            0.5,
            self.publish_diagnostics
        )

        self.status_service = self.create_service(
            Trigger,
            '/bms/get_status',
            self.get_status_callback
        )

        self.get_logger().info(
            f'Layer 02-11 BMS supervisor started: '
            f'battery_topic={self.battery_topic}'
        )

    def battery_callback(self, msg):
        now = time.monotonic()

        self.last_msg = msg
        self.last_receive_monotonic = now
        self.receive_times.append(now)

    def calculate_rate(self):
        if len(self.receive_times) < 2:
            return 0.0

        elapsed = (
            self.receive_times[-1] -
            self.receive_times[0]
        )

        if elapsed <= 0.0:
            return 0.0

        return (
            (len(self.receive_times) - 1) /
            elapsed
        )

    @staticmethod
    def kv(key, value):
        return KeyValue(
            key=str(key),
            value=str(value)
        )

    def make_status(
        self,
        name,
        level,
        message,
        values=None
    ):
        status = DiagnosticStatus()

        status.name = name
        status.hardware_id = 'humanoid_main_bms'
        status.level = level
        status.message = message

        if values is not None:
            status.values = values

        return status

    def communication_status(self):

        name = (
            self.get_parameter('communication_name')
            .get_parameter_value()
            .string_value
        )

        stale_timeout = (
            self.get_parameter('stale_timeout_sec')
            .value
        )

        expected_rate = (
            self.get_parameter('expected_rate_hz')
            .value
        )

        tolerance = (
            self.get_parameter('rate_tolerance_fraction')
            .value
        )

        publisher_count = len(
            self.get_publishers_info_by_topic(
                self.battery_topic
            )
        )

        rate = self.calculate_rate()

        if self.last_receive_monotonic is None:
            age = float('inf')
        else:
            age = (
                time.monotonic() -
                self.last_receive_monotonic
            )

        values = [
            self.kv('topic', self.battery_topic),
            self.kv('publisher_count', publisher_count),
            self.kv('message_age_sec', age),
            self.kv('measured_rate_hz', rate),
            self.kv('expected_rate_hz', expected_rate),
        ]

        if publisher_count == 0:
            return self.make_status(
                name,
                DiagnosticStatus.ERROR,
                'No battery publisher',
                values
            )

        if publisher_count != 1:
            return self.make_status(
                name,
                DiagnosticStatus.ERROR,
                'Battery topic must have exactly one publisher',
                values
            )

        if self.last_msg is None:
            return self.make_status(
                name,
                DiagnosticStatus.ERROR,
                'No battery messages received',
                values
            )

        if age > stale_timeout:
            return self.make_status(
                name,
                DiagnosticStatus.ERROR,
                'Battery data stale',
                values
            )

        minimum_rate = (
            expected_rate *
            (1.0 - tolerance)
        )

        if len(self.receive_times) >= 5:
            if rate < minimum_rate:
                return self.make_status(
                    name,
                    DiagnosticStatus.WARN,
                    'Battery publish rate low',
                    values
                )

        return self.make_status(
            name,
            DiagnosticStatus.OK,
            'Battery communication OK',
            values
        )

    def battery_status(self):

        name = (
            self.get_parameter('battery_name')
            .get_parameter_value()
            .string_value
        )

        if self.last_msg is None:
            return self.make_status(
                name,
                DiagnosticStatus.ERROR,
                'No battery data'
            )

        msg = self.last_msg

        min_voltage = (
            self.get_parameter('min_voltage_v').value
        )

        max_voltage = (
            self.get_parameter('max_voltage_v').value
        )

        require_percentage = (
            self.get_parameter('require_percentage').value
        )

        values = [
            self.kv('voltage_v', msg.voltage),
            self.kv('current_a', msg.current),
            self.kv('percentage', msg.percentage),
            self.kv('present', msg.present),
            self.kv(
                'power_supply_status',
                msg.power_supply_status
            ),
            self.kv(
                'power_supply_health',
                msg.power_supply_health
            ),
        ]

        if not msg.present:
            return self.make_status(
                name,
                DiagnosticStatus.ERROR,
                'Battery not present',
                values
            )

        if not math.isfinite(msg.voltage):
            return self.make_status(
                name,
                DiagnosticStatus.ERROR,
                'Invalid battery voltage',
                values
            )

        if not math.isfinite(msg.current):
            return self.make_status(
                name,
                DiagnosticStatus.ERROR,
                'Invalid battery current',
                values
            )

        if (
            msg.voltage < min_voltage or
            msg.voltage > max_voltage
        ):
            return self.make_status(
                name,
                DiagnosticStatus.ERROR,
                'Battery voltage outside supervisor limits',
                values
            )

        if math.isfinite(msg.percentage):
            if (
                msg.percentage < 0.0 or
                msg.percentage > 1.0
            ):
                return self.make_status(
                    name,
                    DiagnosticStatus.ERROR,
                    'Invalid battery percentage',
                    values
                )
        elif require_percentage:
            return self.make_status(
                name,
                DiagnosticStatus.ERROR,
                'Battery percentage required but unavailable',
                values
            )

        return self.make_status(
            name,
            DiagnosticStatus.OK,
            'Battery measurements OK',
            values
        )

    def temperature_status(self):

        name = (
            self.get_parameter('temperature_name')
            .get_parameter_value()
            .string_value
        )

        require_temperature = (
            self.get_parameter('require_temperature').value
        )

        min_temp = (
            self.get_parameter('min_temperature_c').value
        )

        max_temp = (
            self.get_parameter('max_temperature_c').value
        )

        if self.last_msg is None:
            return self.make_status(
                name,
                DiagnosticStatus.ERROR,
                'No battery data'
            )

        temp = self.last_msg.temperature

        values = [
            self.kv('temperature_c', temp)
        ]

        if not math.isfinite(temp):

            if require_temperature:
                return self.make_status(
                    name,
                    DiagnosticStatus.ERROR,
                    'Battery temperature unavailable',
                    values
                )

            return self.make_status(
                name,
                DiagnosticStatus.OK,
                'Battery temperature not provided',
                values
            )

        if temp < min_temp or temp > max_temp:
            return self.make_status(
                name,
                DiagnosticStatus.ERROR,
                'Battery temperature outside limits',
                values
            )

        return self.make_status(
            name,
            DiagnosticStatus.OK,
            'Battery temperature OK',
            values
        )


    @staticmethod
    def diagnostic_level_to_int(level):
        if isinstance(level, (bytes, bytearray)):
            return level[0]
        return int(level)

    def get_status_callback(self, request, response):

        communication = self.communication_status()
        battery = self.battery_status()
        temperature = self.temperature_status()

        communication_level = self.diagnostic_level_to_int(
            communication.level
        )
        battery_level = self.diagnostic_level_to_int(
            battery.level
        )
        temperature_level = self.diagnostic_level_to_int(
            temperature.level
        )

        overall_level = max(
            communication_level,
            battery_level,
            temperature_level
        )

        publisher_count = len(
            self.get_publishers_info_by_topic(
                self.battery_topic
            )
        )

        rate = self.calculate_rate()

        if self.last_receive_monotonic is None:
            message_age = float('inf')
        else:
            message_age = (
                time.monotonic() -
                self.last_receive_monotonic
            )

        if self.last_msg is None:
            voltage = float('nan')
            current = float('nan')
            percentage = float('nan')
            temperature_value = float('nan')
            present = False
        else:
            voltage = self.last_msg.voltage
            current = self.last_msg.current
            percentage = self.last_msg.percentage
            temperature_value = self.last_msg.temperature
            present = self.last_msg.present

        if overall_level == 0:
            overall_text = 'OK'
            response.success = True
        elif overall_level == 1:
            overall_text = 'WARN'
            response.success = False
        else:
            overall_text = 'ERROR'
            response.success = False

        if math.isfinite(percentage):
            soc_text = f'{percentage * 100.0:.1f}%'
        else:
            soc_text = 'unavailable'

        if math.isfinite(temperature_value):
            temperature_text = f'{temperature_value:.2f} C'
        else:
            temperature_text = 'unavailable'

        response.message = (
            f'overall={overall_text}\n'
            f'publisher_count={publisher_count}\n'
            f'message_age_sec={message_age:.3f}\n'
            f'rate_hz={rate:.3f}\n'
            f'voltage_v={voltage:.3f}\n'
            f'current_a={current:.3f}\n'
            f'soc={soc_text}\n'
            f'temperature={temperature_text}\n'
            f'present={present}\n'
            f'communication={communication.message}\n'
            f'battery={battery.message}\n'
            f'temperature_status={temperature.message}'
        )

        return response

    def publish_diagnostics(self):

        communication = self.communication_status()
        battery = self.battery_status()
        temperature = self.temperature_status()

        worst_level = max(
            communication.level,
            battery.level,
            temperature.level
        )

        summary_name = (
            self.get_parameter('summary_name')
            .get_parameter_value()
            .string_value
        )

        if worst_level == DiagnosticStatus.OK:
            summary_message = 'BMS OK'

        elif worst_level == DiagnosticStatus.WARN:
            summary_message = 'BMS warning'

        else:
            summary_message = 'BMS fault'

        summary = self.make_status(
            summary_name,
            worst_level,
            summary_message,
            [
                self.kv(
                    'communication_level',
                    communication.level
                ),
                self.kv(
                    'battery_level',
                    battery.level
                ),
                self.kv(
                    'temperature_level',
                    temperature.level
                ),
            ]
        )

        array = DiagnosticArray()
        array.header.stamp = (
            self.get_clock().now().to_msg()
        )

        array.status = [
            summary,
            communication,
            battery,
            temperature,
        ]

        self.diag_pub.publish(array)


def main(args=None):
    rclpy.init(args=args)

    node = BmsSupervisor()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
