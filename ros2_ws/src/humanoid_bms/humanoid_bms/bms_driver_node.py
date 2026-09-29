import math
from typing import Optional

import rclpy
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from rclpy.executors import ExternalShutdownException
from sensor_msgs.msg import BatteryState

from .backend import BmsBackend, I2cBmsBackend


class BmsDriverNode(Node):
    """Layer 02-11 BMS driver. Publishes the canonical /battery/status topic."""

    def __init__(self) -> None:
        super().__init__('bms_driver_node')

        # General driver contract.
        self.declare_parameter('backend', 'i2c')
        self.declare_parameter('publish_rate_hz', 10.0)
        self.declare_parameter('frame_id', 'battery_link')
        self.declare_parameter('topic', '/battery/status')
        self.declare_parameter('neutral_current_threshold_a', 0.05)
        self.declare_parameter('design_capacity_ah', float('nan'))
        self.declare_parameter('technology', 'LION')

        # Configurable I2C/SMBus backend.
        # Defaults are compatible with common SBS word registers.
        self.declare_parameter('i2c.bus', 1)
        self.declare_parameter('i2c.address', 11)  # 0x0B
        self.declare_parameter('i2c.voltage_register', 9)  # 0x09
        self.declare_parameter('i2c.current_register', 10)  # 0x0A
        self.declare_parameter('i2c.voltage_scale', 0.001)  # mV -> V
        self.declare_parameter('i2c.current_scale', 0.001)  # mA -> A
        self.declare_parameter('i2c.current_signed', True)
        self.declare_parameter('i2c.soc_register', 13)  # 0x0D; -1 disables
        self.declare_parameter('i2c.soc_scale', 0.01)  # percent -> 0..1
        self.declare_parameter('i2c.temperature_register', 8)  # 0x08; -1 disables
        self.declare_parameter('i2c.temperature_scale', 0.1)  # 0.1 K
        self.declare_parameter('i2c.temperature_offset_c', -273.15)
        self.declare_parameter('i2c.reconnect_interval_sec', 1.0)

        backend_name = str(self.get_parameter('backend').value).strip().lower()
        self._backend: Optional[BmsBackend] = None
        self._backend_name = backend_name
        self._last_error_log_ns = 0
        self._consecutive_read_failures = 0
        self._reconnect_interval_ns = int(
            float(self.get_parameter('i2c.reconnect_interval_sec').value) * 1e9
        )
        self._last_reconnect_attempt_ns = 0

        qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )
        self._topic = str(self.get_parameter('topic').value)
        self._publisher = self.create_publisher(BatteryState, self._topic, qos)

        self._build_backend(initial=True)

        rate_hz = float(self.get_parameter('publish_rate_hz').value)
        if not math.isfinite(rate_hz) or rate_hz <= 0.0:
            raise ValueError('publish_rate_hz must be finite and > 0')
        self._timer = self.create_timer(1.0 / rate_hz, self._on_timer)

        self.get_logger().info(
            f'Layer 02-11 BMS driver started: backend={self._backend_name}, '
            f'topic={self._topic}, rate={rate_hz:.3f} Hz'
        )

    def _build_backend(self, initial: bool = False) -> None:
        if self._backend is not None:
            try:
                self._backend.close()
            except Exception:
                pass
            self._backend = None

        if self._backend_name == 'i2c':
            try:
                self._backend = I2cBmsBackend(
                    bus=int(self.get_parameter('i2c.bus').value),
                    address=int(self.get_parameter('i2c.address').value),
                    voltage_register=int(self.get_parameter('i2c.voltage_register').value),
                    current_register=int(self.get_parameter('i2c.current_register').value),
                    voltage_scale=float(self.get_parameter('i2c.voltage_scale').value),
                    current_scale=float(self.get_parameter('i2c.current_scale').value),
                    current_signed=bool(self.get_parameter('i2c.current_signed').value),
                    soc_register=int(self.get_parameter('i2c.soc_register').value),
                    soc_scale=float(self.get_parameter('i2c.soc_scale').value),
                    temperature_register=int(self.get_parameter('i2c.temperature_register').value),
                    temperature_scale=float(self.get_parameter('i2c.temperature_scale').value),
                    temperature_offset_c=float(
                        self.get_parameter('i2c.temperature_offset_c').value
                    ),
                )
            except Exception as exc:
                if initial:
                    self.get_logger().error(f'Could not initialize I2C BMS backend: {exc}')
                self._backend = None
            return

        raise ValueError(
            f'Unsupported backend {self._backend_name!r}; expected i2c'
        )

    @staticmethod
    def _technology_constant(name: str) -> int:
        table = {
            'UNKNOWN': BatteryState.POWER_SUPPLY_TECHNOLOGY_UNKNOWN,
            'NIMH': BatteryState.POWER_SUPPLY_TECHNOLOGY_NIMH,
            'LION': BatteryState.POWER_SUPPLY_TECHNOLOGY_LION,
            'LIPO': BatteryState.POWER_SUPPLY_TECHNOLOGY_LIPO,
            'LIFE': BatteryState.POWER_SUPPLY_TECHNOLOGY_LIFE,
            'NICD': BatteryState.POWER_SUPPLY_TECHNOLOGY_NICD,
            'LIMN': BatteryState.POWER_SUPPLY_TECHNOLOGY_LIMN,
        }
        return table.get(name.strip().upper(), BatteryState.POWER_SUPPLY_TECHNOLOGY_UNKNOWN)

    def _maybe_reconnect(self) -> None:
        if self._backend_name != 'i2c':
            return
        now_ns = self.get_clock().now().nanoseconds
        if now_ns - self._last_reconnect_attempt_ns < self._reconnect_interval_ns:
            return
        self._last_reconnect_attempt_ns = now_ns
        self._build_backend()

    def _read_sample(self):
        if self._backend is None:
            self._maybe_reconnect()
            return None
        try:
            sample = self._backend.read_sample()
            self._consecutive_read_failures = 0
            return sample
        except Exception as exc:
            self._consecutive_read_failures += 1
            now_ns = self.get_clock().now().nanoseconds
            # Keep logs useful at 10 Hz without flooding the console.
            if now_ns - self._last_error_log_ns >= int(2e9):
                self._last_error_log_ns = now_ns
                self.get_logger().error(
                    f'BMS read failed ({self._consecutive_read_failures} consecutive): {exc}'
                )
            try:
                self._backend.close()
            except Exception:
                pass
            self._backend = None
            return None

    def _publish_invalid_battery(self) -> None:
        """Publish an explicit invalid/unavailable physical BMS state.

        This is NOT virtual battery data.  It keeps the canonical
        /battery/status heartbeat alive while making communication
        failure unambiguous to downstream consumers.
        """

        msg = BatteryState()

        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = str(
            self.get_parameter('frame_id').value
        )

        # No physical measurement is available.
        msg.voltage = float('nan')
        msg.current = float('nan')
        msg.temperature = float('nan')
        msg.charge = float('nan')
        msg.capacity = float('nan')
        msg.percentage = float('nan')

        # This is configuration metadata, not fabricated measurement data.
        msg.design_capacity = float(
            self.get_parameter('design_capacity_ah').value
        )

        msg.power_supply_status = (
            BatteryState.POWER_SUPPLY_STATUS_UNKNOWN
        )

        msg.power_supply_health = (
            BatteryState.POWER_SUPPLY_HEALTH_UNSPEC_FAILURE
        )

        msg.power_supply_technology = (
            self._technology_constant(
                str(
                    self.get_parameter(
                        'technology'
                    ).value
                )
            )
        )

        # False explicitly means the physical BMS/battery
        # is not currently confirmed by the driver.
        msg.present = False

        msg.cell_voltage = []
        msg.cell_temperature = []

        msg.location = 'main_battery'
        msg.serial_number = ''

        self._publisher.publish(msg)


    def _on_timer(self) -> None:
        sample = self._read_sample()

        if sample is None:
            self._publish_invalid_battery()
            return

        if (
            not math.isfinite(sample.voltage_v)
            or
            not math.isfinite(sample.current_a)
        ):
            self.get_logger().error(
                'BMS returned non-finite voltage/current; '
                'publishing invalid BatteryState'
            )

            self._publish_invalid_battery()
            return

        msg = BatteryState()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = str(self.get_parameter('frame_id').value)

        msg.voltage = float(sample.voltage_v)
        msg.current = float(sample.current_a)
        msg.charge = float('nan')
        msg.capacity = float('nan')
        msg.design_capacity = float(self.get_parameter('design_capacity_ah').value)
        msg.percentage = (
            float(sample.percentage)
            if sample.percentage is not None
            else float('nan')
        )
        msg.temperature = (
            float(sample.temperature_c)
            if sample.temperature_c is not None
            else float('nan')
        )
        msg.present = True
        msg.power_supply_health = BatteryState.POWER_SUPPLY_HEALTH_UNKNOWN
        msg.power_supply_technology = self._technology_constant(
            str(self.get_parameter('technology').value)
        )

        neutral = abs(float(self.get_parameter('neutral_current_threshold_a').value))
        if msg.current > neutral:
            msg.power_supply_status = BatteryState.POWER_SUPPLY_STATUS_CHARGING
        elif msg.current < -neutral:
            msg.power_supply_status = BatteryState.POWER_SUPPLY_STATUS_DISCHARGING
        else:
            msg.power_supply_status = BatteryState.POWER_SUPPLY_STATUS_NOT_CHARGING

        msg.cell_voltage = [float(v) for v in sample.cell_voltage_v]
        msg.cell_temperature = []
        msg.location = 'main_battery'
        msg.serial_number = sample.serial_number

        self._publisher.publish(msg)

    def destroy_node(self):
        if self._backend is not None:
            try:
                self._backend.close()
            except Exception:
                pass
        return super().destroy_node()


def main(args=None) -> None:
    rclpy.init(args=args)
    node = None
    try:
        node = BmsDriverNode()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
