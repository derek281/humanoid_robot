import json
import time

import rclpy
from rclpy.node import Node

from std_msgs.msg import String

from humanoid_estop.backends.virtual_estop_backend import (
    VirtualEstopBackend,
)


class EstopDriverNode(Node):

    def __init__(self):
        super().__init__('estop_driver_node')

        self.declare_parameter(
            'backend',
            'virtual',
        )

        self.declare_parameter(
            'publish_rate_hz',
            20.0,
        )

        self.declare_parameter(
            'contactor_open_timeout_sec',
            0.25,
        )

        self.declare_parameter(
            'virtual.hardware_online',
            True,
        )

        self.declare_parameter(
            'virtual.estop_pressed',
            False,
        )

        self.declare_parameter(
            'virtual.safety_relay_ok',
            True,
        )

        self.declare_parameter(
            'virtual.reset_required',
            False,
        )

        self.declare_parameter(
            'virtual.contactor_closed',
            True,
        )

        backend_name = str(
            self.get_parameter(
                'backend'
            ).value
        )

        if backend_name == 'virtual':

            self._backend = VirtualEstopBackend(
                self
            )

        else:

            raise RuntimeError(
                f'Unknown E-stop backend: '
                f'{backend_name}'
            )

        self._state_pub = self.create_publisher(
            String,
            '/humanoid/hardware/estop_state',
            10,
        )

        self._sequence = 0
        self._estop_active_since = None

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
            'Layer 02-13 E-stop driver started'
        )

        self.get_logger().info(
            f'backend={backend_name}'
        )

    def _evaluate_state(
        self,
        sample,
        now,
    ):
        hardware_online = bool(
            sample['hardware_online']
        )

        estop_pressed = bool(
            sample['estop_pressed']
        )

        safety_relay_ok = bool(
            sample['safety_relay_ok']
        )

        reset_required = bool(
            sample['reset_required']
        )

        contactor_closed = bool(
            sample['contactor_closed']
        )

        timeout_sec = float(
            self.get_parameter(
                'contactor_open_timeout_sec'
            ).value
        )

        contactor_fault = False

        if not hardware_online:

            self._estop_active_since = None

            return (
                'UNKNOWN',
                contactor_fault,
            )

        if not safety_relay_ok:

            self._estop_active_since = None

            return (
                'HARDWARE_FAULT',
                contactor_fault,
            )

        if estop_pressed:

            if self._estop_active_since is None:
                self._estop_active_since = now

            active_sec = (
                now
                - self._estop_active_since
            )

            if (
                contactor_closed
                and active_sec >= timeout_sec
            ):
                contactor_fault = True

                return (
                    'HARDWARE_FAULT',
                    contactor_fault,
                )

            return (
                'ACTIVE',
                contactor_fault,
            )

        self._estop_active_since = None

        if reset_required:

            return (
                'RESET_REQUIRED',
                contactor_fault,
            )

        return (
            'CLEAR',
            contactor_fault,
        )

    def _update(self):

        now = time.monotonic()

        sample = self._backend.read()

        state, contactor_fault = (
            self._evaluate_state(
                sample,
                now,
            )
        )

        self._sequence += 1

        backend_name = str(
            self.get_parameter(
                'backend'
            ).value
        )

        hardware_online = bool(
            sample['hardware_online']
        )

        estop_pressed = bool(
            sample['estop_pressed']
        )

        safety_relay_ok = bool(
            sample['safety_relay_ok']
        )

        reset_required = bool(
            sample['reset_required']
        )

        contactor_closed = bool(
            sample['contactor_closed']
        )

        source_class = (
            'TEST'
            if backend_name == 'virtual'
            else 'PRODUCTION'
        )

        hardware_latched = (
            estop_pressed
            or reset_required
        )

        actuator_power_permitted = (
            hardware_online
            and safety_relay_ok
            and not estop_pressed
            and not reset_required
            and contactor_closed
            and not contactor_fault
        )

        payload = {
            'schema_version': 1,
            'sequence': self._sequence,

            # Required Layer 04-05 interface fields.
            'source': 'estop_driver_node',
            'source_class': source_class,
            'source_valid': True,

            'communication_ok':
                hardware_online,

            'hardware_estop_active':
                estop_pressed,

            'hardware_reset_required':
                reset_required,

            'hardware_latched':
                hardware_latched,

            # Hardware telemetry.
            'channel_a_healthy': None,
            'channel_b_healthy': None,

            'safety_controller_healthy':
                safety_relay_ok,

            'actuator_power_permitted':
                actuator_power_permitted,

            'contactor_feedback_closed':
                contactor_closed,

            # Layer 02-13 diagnostic fields.
            'backend':
                backend_name,

            'state':
                state,

            'estop_state':
                state,

            'clear':
                state == 'CLEAR',

            'active':
                state == 'ACTIVE',

            'estop_active':
                estop_pressed,

            'hardware_online':
                hardware_online,

            'estop_pressed':
                estop_pressed,

            'safety_relay_ok':
                safety_relay_ok,

            'reset_required':
                reset_required,

            'contactor_closed':
                contactor_closed,

            'contactor_fault':
                contactor_fault,

            'hardware_fault':
                state == 'HARDWARE_FAULT',
        }

        msg = String()

        msg.data = json.dumps(
            payload,
            separators=(',', ':'),
        )

        self._state_pub.publish(
            msg
        )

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


def main(args=None):

    rclpy.init(args=args)

    node = EstopDriverNode()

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
