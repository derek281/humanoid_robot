#!/usr/bin/env python3

import math
from typing import Optional, Tuple

import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from diagnostic_msgs.msg import DiagnosticStatus
from diagnostic_msgs.msg import KeyValue
from rclpy.clock import JumpThreshold
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy
from rclpy.qos import HistoryPolicy
from rclpy.qos import QoSProfile
from rclpy.qos import ReliabilityPolicy
from rclpy.executors import ExternalShutdownException
from sensor_msgs.msg import BatteryState

from humanoid_control_msgs.msg import PowerState


class PowerMonitorNode(Node):
    """Convert raw BMS telemetry into canonical power health."""

    def __init__(self) -> None:
        super().__init__('power_monitor_node')

        self.declare_parameter(
            'input_topic',
            '/battery/status',
        )
        self.declare_parameter(
            'output_topic',
            '/humanoid/state/power',
        )
        self.declare_parameter(
            'publish_rate_hz',
            10.0,
        )
        self.declare_parameter(
            'stale_timeout_sec',
            1.0,
        )

        self.declare_parameter(
            'low_voltage_v',
            43.0,
        )
        self.declare_parameter(
            'critical_voltage_v',
            40.3,
        )
        self.declare_parameter(
            'overvoltage_v',
            55.0,
        )

        self.declare_parameter(
            'low_percentage',
            0.20,
        )
        self.declare_parameter(
            'critical_percentage',
            0.10,
        )

        self.declare_parameter(
            'high_temperature_c',
            55.0,
        )
        self.declare_parameter(
            'critical_temperature_c',
            65.0,
        )

        self.input_topic = str(
            self.get_parameter('input_topic').value
        )
        self.output_topic = str(
            self.get_parameter('output_topic').value
        )

        publish_rate_hz = float(
            self.get_parameter('publish_rate_hz').value
        )

        self.stale_timeout_sec = float(
            self.get_parameter('stale_timeout_sec').value
        )

        self.low_voltage_v = float(
            self.get_parameter('low_voltage_v').value
        )
        self.critical_voltage_v = float(
            self.get_parameter('critical_voltage_v').value
        )
        self.overvoltage_v = float(
            self.get_parameter('overvoltage_v').value
        )

        self.low_percentage = float(
            self.get_parameter('low_percentage').value
        )
        self.critical_percentage = float(
            self.get_parameter('critical_percentage').value
        )

        self.high_temperature_c = float(
            self.get_parameter('high_temperature_c').value
        )
        self.critical_temperature_c = float(
            self.get_parameter(
                'critical_temperature_c'
            ).value
        )

        self._validate_parameters(publish_rate_hz)

        input_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        output_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )

        self._battery: Optional[BatteryState] = None
        self._received_time = None
        self._sequence = 0
        self._clock_jump_handle = self.get_clock().create_jump_callback(
            JumpThreshold(
                min_forward=None,
                min_backward=Duration(nanoseconds=-1),
                on_clock_change=True,
            ),
            post_callback=self._clear_battery_after_clock_jump,
        )

        self.create_subscription(
            BatteryState,
            self.input_topic,
            self._battery_callback,
            input_qos,
        )

        self._power_publisher = self.create_publisher(
            PowerState,
            self.output_topic,
            output_qos,
        )

        self._diagnostic_publisher = self.create_publisher(
            DiagnosticArray,
            '/diagnostics',
            10,
        )

        self.create_timer(
            1.0 / publish_rate_hz,
            self._publish_state,
        )

        self.get_logger().info(
            f'Power monitor ready: '
            f'{self.input_topic} -> {self.output_topic} '
            f'at {publish_rate_hz:.1f} Hz'
        )

    def _validate_parameters(
        self,
        publish_rate_hz: float,
    ) -> None:
        if publish_rate_hz <= 0.0:
            raise ValueError(
                'publish_rate_hz must be greater than zero'
            )

        if self.stale_timeout_sec <= 0.0:
            raise ValueError(
                'stale_timeout_sec must be greater than zero'
            )

        if not (
            0.0
            < self.critical_voltage_v
            < self.low_voltage_v
            < self.overvoltage_v
        ):
            raise ValueError(
                'Require critical_voltage_v '
                '< low_voltage_v < overvoltage_v'
            )

        if not (
            0.0
            <= self.critical_percentage
            < self.low_percentage
            <= 1.0
        ):
            raise ValueError(
                'Require 0 <= critical_percentage '
                '< low_percentage <= 1'
            )

        if (
            self.critical_temperature_c
            <= self.high_temperature_c
        ):
            raise ValueError(
                'critical_temperature_c must exceed '
                'high_temperature_c'
            )

    def _battery_callback(
        self,
        msg: BatteryState,
    ) -> None:
        self._battery = msg
        self._received_time = self.get_clock().now()

    def _clear_battery_after_clock_jump(self, _jump) -> None:
        self._battery = None
        self._received_time = None

    @staticmethod
    def _finite(value: float) -> bool:
        return math.isfinite(float(value))

    def _classify(
        self,
        msg: BatteryState,
        fresh: bool,
        voltage_valid: bool,
        current_valid: bool,
        percentage_valid: bool,
        temperature_valid: bool,
    ) -> Tuple[int, str, int]:

        if not fresh:
            return (
                PowerState.HEALTH_STALE,
                'Battery telemetry is stale.',
                DiagnosticStatus.ERROR,
            )

        if not msg.present:
            return (
                PowerState.HEALTH_INVALID,
                'Battery is not present.',
                DiagnosticStatus.ERROR,
            )

        if not voltage_valid or not current_valid:
            return (
                PowerState.HEALTH_INVALID,
                'Battery voltage or current is invalid.',
                DiagnosticStatus.ERROR,
            )

        known_bad_bms_health = (
            msg.power_supply_health
            not in (
                BatteryState.POWER_SUPPLY_HEALTH_UNKNOWN,
                BatteryState.POWER_SUPPLY_HEALTH_GOOD,
            )
        )

        if known_bad_bms_health:
            return (
                PowerState.HEALTH_BMS_FAULT,
                (
                    'BMS reported health code '
                    f'{msg.power_supply_health}.'
                ),
                DiagnosticStatus.ERROR,
            )

        if msg.voltage >= self.overvoltage_v:
            return (
                PowerState.HEALTH_CRITICAL,
                (
                    'Battery voltage exceeds the '
                    'configured overvoltage limit.'
                ),
                DiagnosticStatus.ERROR,
            )

        if (
            temperature_valid
            and msg.temperature
            >= self.critical_temperature_c
        ):
            return (
                PowerState.HEALTH_CRITICAL,
                (
                    'Battery temperature exceeds '
                    'the critical limit.'
                ),
                DiagnosticStatus.ERROR,
            )

        if (
            msg.voltage <= self.critical_voltage_v
            or (
                percentage_valid
                and msg.percentage
                <= self.critical_percentage
            )
        ):
            return (
                PowerState.HEALTH_CRITICAL,
                'Battery energy is at a critical level.',
                DiagnosticStatus.ERROR,
            )

        if (
            temperature_valid
            and msg.temperature
            >= self.high_temperature_c
        ):
            return (
                PowerState.HEALTH_WARNING,
                'Battery temperature is high.',
                DiagnosticStatus.WARN,
            )

        if (
            msg.voltage <= self.low_voltage_v
            or (
                percentage_valid
                and msg.percentage
                <= self.low_percentage
            )
        ):
            return (
                PowerState.HEALTH_WARNING,
                'Battery energy is low.',
                DiagnosticStatus.WARN,
            )

        return (
            PowerState.HEALTH_NORMAL,
            'Battery power state is normal.',
            DiagnosticStatus.OK,
        )

    def _publish_state(self) -> None:
        now = self.get_clock().now()

        output = PowerState()
        output.sequence = self._sequence
        self._sequence += 1

        if (
            self._battery is None
            or self._received_time is None
        ):
            output.source_stamp = now.to_msg()
            output.source_age_sec = math.inf
            output.health_state = (
                PowerState.HEALTH_UNKNOWN
            )
            output.status_message = (
                'No battery telemetry has been received.'
            )

            self._power_publisher.publish(output)
            self._publish_diagnostics(
                output,
                DiagnosticStatus.WARN,
            )
            return

        msg = self._battery

        source_stamp_is_zero = (
            msg.header.stamp.sec == 0
            and msg.header.stamp.nanosec == 0
        )

        if source_stamp_is_zero:
            output.source_stamp = (
                self._received_time.to_msg()
            )
        else:
            output.source_stamp = msg.header.stamp

        output.source_age_sec = float(
            (now - self._received_time).nanoseconds
        ) / 1.0e9

        output.voltage_v = float(msg.voltage)
        output.current_a = float(msg.current)

        if (
            self._finite(msg.voltage)
            and self._finite(msg.current)
        ):
            output.electrical_power_w = float(
                msg.voltage * msg.current
            )
        else:
            output.electrical_power_w = math.nan

        output.percentage = float(msg.percentage)
        output.temperature_c = float(msg.temperature)

        output.power_supply_status = int(
            msg.power_supply_status
        )
        output.power_supply_health = int(
            msg.power_supply_health
        )
        output.present = bool(msg.present)

        output.input_fresh = (
            0.0 <= output.source_age_sec
            <= self.stale_timeout_sec
        )

        output.voltage_valid = (
            self._finite(msg.voltage)
            and msg.voltage > 0.0
        )

        output.current_valid = self._finite(
            msg.current
        )

        output.percentage_valid = (
            self._finite(msg.percentage)
            and 0.0 <= msg.percentage <= 1.0
        )

        output.temperature_valid = self._finite(
            msg.temperature
        )

        (
            health_state,
            status_message,
            diagnostic_level,
        ) = self._classify(
            msg=msg,
            fresh=output.input_fresh,
            voltage_valid=output.voltage_valid,
            current_valid=output.current_valid,
            percentage_valid=output.percentage_valid,
            temperature_valid=output.temperature_valid,
        )

        output.health_state = health_state
        output.status_message = status_message

        output.state_valid = (
            output.input_fresh
            and output.present
            and output.voltage_valid
            and output.current_valid
        )

        self._power_publisher.publish(output)

        self._publish_diagnostics(
            output,
            diagnostic_level,
        )

    def _publish_diagnostics(
        self,
        state: PowerState,
        level: int,
    ) -> None:
        diagnostic = DiagnosticArray()
        diagnostic.header.stamp = (
            self.get_clock().now().to_msg()
        )

        status = DiagnosticStatus()
        status.level = level
        status.name = 'humanoid/power_monitor'
        status.hardware_id = 'battery_bms'
        status.message = state.status_message

        status.values = [
            KeyValue(
                key='input_topic',
                value=self.input_topic,
            ),
            KeyValue(
                key='output_topic',
                value=self.output_topic,
            ),
            KeyValue(
                key='source_age_sec',
                value=f'{state.source_age_sec:.3f}',
            ),
            KeyValue(
                key='voltage_v',
                value=f'{state.voltage_v:.3f}',
            ),
            KeyValue(
                key='current_a',
                value=f'{state.current_a:.3f}',
            ),
            KeyValue(
                key='electrical_power_w',
                value=(
                    f'{state.electrical_power_w:.3f}'
                ),
            ),
            KeyValue(
                key='percentage',
                value=f'{state.percentage:.3f}',
            ),
            KeyValue(
                key='present',
                value=str(state.present),
            ),
            KeyValue(
                key='input_fresh',
                value=str(state.input_fresh),
            ),
            KeyValue(
                key='state_valid',
                value=str(state.state_valid),
            ),
            KeyValue(
                key='health_state',
                value=str(state.health_state),
            ),
        ]

        diagnostic.status = [status]

        self._diagnostic_publisher.publish(
            diagnostic
        )


def main(args=None) -> None:
    rclpy.init(args=args)

    node = PowerMonitorNode()

    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
