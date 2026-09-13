import json
import time

import rclpy
from rclpy.node import Node

from std_msgs.msg import Bool
from std_msgs.msg import String

from humanoid_power_panel.backends.virtual_gpio_backend import (
    VirtualGpioBackend,
)

from humanoid_power_panel.backends.physical_gpio_backend import (
    PhysicalGpioBackend,
)


class PowerPanelDriverNode(Node):

    def __init__(self):
        super().__init__('power_panel_driver_node')

        self.declare_parameter(
            'backend',
            'virtual',
        )

        self.declare_parameter(
            'publish_rate_hz',
            20.0,
        )

        self.declare_parameter(
            'shutdown.hold_sec',
            2.0,
        )

        self.declare_parameter(
            'virtual.shutdown_button_pressed',
            False,
        )

        backend_name = str(
            self.get_parameter(
                'backend'
            ).value
        )

        if backend_name == 'virtual':

            self._backend = VirtualGpioBackend(
                self
            )

        elif backend_name == 'physical':

            self._backend = PhysicalGpioBackend(
                self
            )

        else:

            raise RuntimeError(
                f'Unknown power-panel backend: '
                f'{backend_name}'
            )

        self._shutdown_button_pub = (
            self.create_publisher(
                Bool,
                '/humanoid/hardware/shutdown_button',
                10,
            )
        )

        self._shutdown_request_pub = (
            self.create_publisher(
                Bool,
                '/humanoid/hardware/'
                'panel_shutdown_request',
                10,
            )
        )

        self.declare_parameter(
            'physical.gpio_chip',
            '/dev/gpiochip1',
        )

        self.declare_parameter(
            'physical.shutdown_line_offset',
            -1,
        )

        self.declare_parameter(
            'physical.lamp_line_offset',
            -1,
        )

        self.declare_parameter(
            'physical.shutdown_active_low',
            True,
        )

        self.declare_parameter(
            'physical.lamp_active_high',
            True,
        )

        self._state_pub = self.create_publisher(
            String,
            '/humanoid/hardware/power_panel_state',
            10,
        )

        self._button_active_since = None
        self._sequence = 0

        # Lamp comes on when this NanoPC driver has
        # successfully initialized.
        self._backend.set_boot_lamp(True)

        publish_rate = float(
            self.get_parameter(
                'publish_rate_hz'
            ).value
        )

        if publish_rate <= 0.0:
            raise RuntimeError(
                'publish_rate_hz must be > 0'
            )

        self._timer = self.create_timer(
            1.0 / publish_rate,
            self._update,
        )

        self.get_logger().info(
            'Layer 02-13 power panel driver started'
        )

        self.get_logger().info(
            f'backend={backend_name}, '
            'boot_lamp=ON'
        )

    def _update(self):
        now = time.monotonic()

        button_pressed = bool(
            self._backend.read_shutdown_button()
        )

        hold_required = float(
            self.get_parameter(
                'shutdown.hold_sec'
            ).value
        )

        if button_pressed:

            if self._button_active_since is None:
                self._button_active_since = now

            hold_sec = (
                now
                - self._button_active_since
            )

        else:

            self._button_active_since = None
            hold_sec = 0.0

        shutdown_requested = (
            button_pressed
            and hold_sec >= hold_required
        )

        button_msg = Bool()
        button_msg.data = button_pressed

        request_msg = Bool()
        request_msg.data = shutdown_requested

        self._shutdown_button_pub.publish(
            button_msg
        )

        self._shutdown_request_pub.publish(
            request_msg
        )

        self._sequence += 1

        state = {
            'schema_version': 1,
            'sequence': self._sequence,
            'backend': str(
                self.get_parameter(
                    'backend'
                ).value
            ),
            'shutdown_button_pressed':
                button_pressed,
            'shutdown_hold_sec':
                round(hold_sec, 3),
            'shutdown_requested':
                shutdown_requested,
            'boot_lamp_on':
                self._backend.boot_lamp_state(),
        }

        msg = String()
        msg.data = json.dumps(
            state,
            separators=(',', ':'),
        )

        self._state_pub.publish(msg)

    def destroy_node(self):

        if hasattr(self, '_backend'):

            self._backend.set_boot_lamp(
                False
            )

            close_fn = getattr(
                self._backend,
                'close',
                None,
            )

            if callable(close_fn):
                close_fn()

        return super().destroy_node()


def main(args=None):

    rclpy.init(args=args)

    node = PowerPanelDriverNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
