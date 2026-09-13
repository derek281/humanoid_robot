import json
import time

import rclpy
from rclpy.node import Node

from std_msgs.msg import Bool
from std_msgs.msg import String

from humanoid_futaba.backends.virtual_pwm_backend import (
    VirtualPwmBackend,
)

from humanoid_futaba.backends.physical_pwm_backend import (
    PhysicalPwmBackend,
)


class FutabaDriverNode(Node):

    def __init__(self):
        super().__init__('futaba_driver_node')

        # General configuration
        self.declare_parameter('backend', 'virtual')
        self.declare_parameter('channel', 6)
        self.declare_parameter('publish_rate_hz', 50.0)

        # PWM validation range
        self.declare_parameter('minimum_valid_us', 800.0)
        self.declare_parameter('maximum_valid_us', 2200.0)

        # Shutdown-channel configuration
        self.declare_parameter(
            'shutdown.threshold_us',
            1800.0,
        )
        self.declare_parameter(
            'shutdown.active_high',
            True,
        )
        self.declare_parameter(
            'shutdown.hold_sec',
            2.0,
        )

        # Virtual backend controls
        self.declare_parameter(
            'virtual.signal_present',
            True,
        )

        self.declare_parameter(
            'physical.gpio_chip',
            '/dev/gpiochip1',
        )

        self.declare_parameter(
            'physical.gpio_line_offset',
            -1,
        )

        self.declare_parameter(
            'physical.signal_timeout_sec',
            0.20,
        )
        self.declare_parameter(
            'virtual.pulse_width_us',
            1500.0,
        )

        backend_name = str(
            self.get_parameter('backend').value
        )

        if backend_name == 'virtual':

            self._backend = VirtualPwmBackend(
                self
            )

        elif backend_name == 'physical':

            self._backend = PhysicalPwmBackend(
                self
            )

        else:

            raise RuntimeError(
                f'Unknown Futaba backend: '
                f'{backend_name}'
            )

        self._backend = VirtualPwmBackend(self)

        self._state_pub = self.create_publisher(
            String,
            '/humanoid/hardware/futaba_state',
            10,
        )

        self._shutdown_pub = self.create_publisher(
            Bool,
            '/humanoid/hardware/rc_shutdown_request',
            10,
        )

        self._shutdown_active_since = None
        self._sequence = 0

        publish_rate = float(
            self.get_parameter(
                'publish_rate_hz'
            ).value
        )

        if publish_rate <= 0.0:
            raise ValueError(
                'publish_rate_hz must be > 0'
            )

        self._timer = self.create_timer(
            1.0 / publish_rate,
            self._update,
        )

        self.get_logger().info(
            'Layer 02-13 Futaba driver started'
        )
        self.get_logger().info(
            f'backend={backend_name}, '
            'interface=pwm_input_capture'
        )

    def _normalize(self, pulse_us, minimum, maximum):
        if maximum <= minimum:
            return 0.0

        value = (
            (pulse_us - minimum)
            / (maximum - minimum)
        )

        value = (value * 2.0) - 1.0

        return max(-1.0, min(1.0, value))

    def _update(self):
        now = time.monotonic()

        sample = self._backend.read()

        signal_present = bool(
            sample['signal_present']
        )

        pulse_us = float(
            sample['pulse_width_us']
        )

        channel = int(
            self.get_parameter('channel').value
        )

        minimum = float(
            self.get_parameter(
                'minimum_valid_us'
            ).value
        )

        maximum = float(
            self.get_parameter(
                'maximum_valid_us'
            ).value
        )

        threshold = float(
            self.get_parameter(
                'shutdown.threshold_us'
            ).value
        )

        active_high = bool(
            self.get_parameter(
                'shutdown.active_high'
            ).value
        )

        hold_required = float(
            self.get_parameter(
                'shutdown.hold_sec'
            ).value
        )

        signal_valid = (
            signal_present
            and minimum <= pulse_us <= maximum
        )

        if not signal_present:
            receiver_state = 'DISCONNECTED'
        elif not signal_valid:
            receiver_state = 'INVALID'
        else:
            receiver_state = 'CONNECTED'

        normalized = 0.0

        if signal_valid:
            normalized = self._normalize(
                pulse_us,
                minimum,
                maximum,
            )

        shutdown_switch = False

        if signal_valid:
            if active_high:
                shutdown_switch = (
                    pulse_us >= threshold
                )
            else:
                shutdown_switch = (
                    pulse_us <= threshold
                )

        if shutdown_switch:
            if self._shutdown_active_since is None:
                self._shutdown_active_since = now

            shutdown_hold_sec = (
                now - self._shutdown_active_since
            )
        else:
            self._shutdown_active_since = None
            shutdown_hold_sec = 0.0

        shutdown_requested = (
            signal_valid
            and shutdown_switch
            and shutdown_hold_sec >= hold_required
        )

        # Critical policy:
        # Missing or invalid RC signal NEVER requests shutdown.
        if not signal_valid:
            shutdown_requested = False
            shutdown_hold_sec = 0.0
            self._shutdown_active_since = None

        self._sequence += 1

        state = {
            'schema_version': 1,
            'sequence': self._sequence,
            'backend': str(
                self.get_parameter(
                    'backend'
                ).value
            ),
            'interface': 'pwm_input_capture',
            'receiver': 'Futaba R7208SB',
            'channel': channel,
            'receiver_state': receiver_state,
            'signal_present': signal_present,
            'signal_valid': signal_valid,
            'pulse_width_us': round(
                pulse_us,
                1,
            ),
            'normalized': round(
                normalized,
                4,
            ),
            'shutdown_switch': shutdown_switch,
            'shutdown_hold_sec': round(
                shutdown_hold_sec,
                3,
            ),
            'shutdown_requested': shutdown_requested,
        }

        state_msg = String()
        state_msg.data = json.dumps(
            state,
            separators=(',', ':'),
        )

        shutdown_msg = Bool()
        shutdown_msg.data = shutdown_requested

        self._state_pub.publish(state_msg)
        self._shutdown_pub.publish(shutdown_msg)


def main(args=None):
    rclpy.init(args=args)

    node = FutabaDriverNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

def destroy_node(self):

    if hasattr(self, '_backend'):
        close_fn = getattr(
            self._backend,
            'close',
            None,
        )

        if callable(close_fn):
            close_fn()

    return super().destroy_node()


if __name__ == '__main__':
    main()
