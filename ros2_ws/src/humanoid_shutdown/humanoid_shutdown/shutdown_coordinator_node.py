import json
import time

import rclpy
from rclpy.node import Node

from std_msgs.msg import Bool
from std_msgs.msg import String
from std_srvs.srv import Trigger


class ShutdownCoordinatorNode(Node):

    def __init__(self):
        super().__init__(
            'shutdown_coordinator_node'
        )

        self.declare_parameter(
            'publish_rate_hz',
            10.0,
        )

        self.declare_parameter(
            'input_timeout_sec',
            1.0,
        )

        self.declare_parameter(
            'motion_inhibit_timeout_sec',
            3.0,
        )

        self.declare_parameter(
            'jetson_ack_timeout_sec',
            5.0,
        )

        self.declare_parameter(
            'nanopc_ack_timeout_sec',
            5.0,
        )

        self.declare_parameter(
            'execution_enabled',
            False,
        )

        self._rc_request = False
        self._panel_request = False

        self._rc_received = False
        self._panel_received = False

        self._rc_last_time = None
        self._panel_last_time = None

        self._shutdown_latched = False
        self._active_sources = set()

        self._motion_status = None
        self._motion_status_time = None

        self._jetson_ack = False
        self._nanopc_ack = False

        self._jetson_request = False
        self._nanopc_request = False

        self._sequence_state = 'IDLE'
        self._state_since = time.monotonic()

        self._sequence = 0

        self.create_subscription(
            Bool,
            '/humanoid/hardware/rc_shutdown_request',
            self._on_rc,
            10,
        )

        self.create_subscription(
            Bool,
            '/humanoid/hardware/panel_shutdown_request',
            self._on_panel,
            10,
        )

        self.create_subscription(
            String,
            '/humanoid/safety/shutdown_inhibit_status',
            self._on_motion_status,
            10,
        )

        self.create_subscription(
            Bool,
            '/humanoid/system/shutdown/jetson_ack',
            self._on_jetson_ack,
            10,
        )

        self.create_subscription(
            Bool,
            '/humanoid/system/shutdown/nanopc_ack',
            self._on_nanopc_ack,
            10,
        )

        self._shutdown_pub = self.create_publisher(
            Bool,
            '/humanoid/system/shutdown_request',
            10,
        )

        self._motion_pub = self.create_publisher(
            Bool,
            '/humanoid/system/motion_inhibit_request',
            10,
        )

        self._jetson_pub = self.create_publisher(
            Bool,
            '/humanoid/system/shutdown/jetson_request',
            10,
        )

        self._nanopc_pub = self.create_publisher(
            Bool,
            '/humanoid/system/shutdown/nanopc_request',
            10,
        )

        self._status_pub = self.create_publisher(
            String,
            '/humanoid/system/shutdown_status',
            10,
        )

        self.create_service(
            Trigger,
            '/humanoid/system/reset_shutdown_request',
            self._on_reset,
        )

        rate = float(
            self.get_parameter(
                'publish_rate_hz'
            ).value
        )

        self._timer = self.create_timer(
            1.0 / rate,
            self._update,
        )

        self.get_logger().info(
            'Layer 02-13 shutdown coordinator started'
        )

        self.get_logger().info(
            'Distributed shutdown sequencing enabled; '
            'actual OS shutdown disabled'
        )

    def _set_state(
        self,
        state,
    ):
        if state != self._sequence_state:

            self._sequence_state = state
            self._state_since = time.monotonic()

            self.get_logger().info(
                f'Shutdown sequence state: {state}'
            )

    def _on_rc(
        self,
        msg,
    ):
        self._rc_received = True
        self._rc_last_time = time.monotonic()
        self._rc_request = bool(msg.data)

        if self._rc_request:
            self._shutdown_latched = True
            self._active_sources.add(
                'FUTABA_RC'
            )

    def _on_panel(
        self,
        msg,
    ):
        self._panel_received = True
        self._panel_last_time = (
            time.monotonic()
        )

        self._panel_request = bool(
            msg.data
        )

        if self._panel_request:
            self._shutdown_latched = True
            self._active_sources.add(
                'PANEL_BUTTON'
            )

    def _on_motion_status(
        self,
        msg,
    ):
        try:
            payload = json.loads(
                msg.data
            )

            if isinstance(
                payload,
                dict,
            ):
                self._motion_status = payload
                self._motion_status_time = (
                    time.monotonic()
                )

        except (
            json.JSONDecodeError,
            TypeError,
        ):
            self._motion_status = None

    def _on_jetson_ack(
        self,
        msg,
    ):
        self._jetson_ack = bool(
            msg.data
        )

    def _on_nanopc_ack(
        self,
        msg,
    ):
        self._nanopc_ack = bool(
            msg.data
        )

    def _on_reset(
        self,
        request,
        response,
    ):
        del request

        if (
            self._rc_request
            or self._panel_request
        ):
            response.success = False
            response.message = (
                'Shutdown source is still active'
            )

            return response

        self._shutdown_latched = False
        self._active_sources.clear()

        self._jetson_request = False
        self._nanopc_request = False

        self._jetson_ack = False
        self._nanopc_ack = False

        self._set_state(
            'IDLE'
        )

        response.success = True
        response.message = (
            'Shutdown sequence reset'
        )

        return response

    def _advance_sequence(
        self,
        now,
    ):

        if not self._shutdown_latched:

            self._jetson_request = False
            self._nanopc_request = False

            self._set_state(
                'IDLE'
            )

            return

        if self._sequence_state == 'IDLE':

            self._set_state(
                'WAIT_MOTION_INHIBIT'
            )

            return

        state_age = (
            now
            - self._state_since
        )

        if (
            self._sequence_state
            == 'WAIT_MOTION_INHIBIT'
        ):
            motion_ok = False

            if (
                self._motion_status is not None
                and self._motion_status_time is not None
            ):
                motion_age = (
                    now
                    - self._motion_status_time
                )

                motion_ok = (
                    motion_age <= 1.0
                    and self._motion_status.get(
                        'state'
                    ) == 'INHIBITED'
                    and self._motion_status.get(
                        'motion_allowed'
                    ) is False
                )

            if motion_ok:

                self._jetson_request = True

                self._set_state(
                    'WAIT_JETSON_ACK'
                )

                return

            timeout = float(
                self.get_parameter(
                    'motion_inhibit_timeout_sec'
                ).value
            )

            if state_age > timeout:

                self._set_state(
                    'ERROR_MOTION_INHIBIT_TIMEOUT'
                )

            return

        if (
            self._sequence_state
            == 'WAIT_JETSON_ACK'
        ):

            self._jetson_request = True

            if self._jetson_ack:

                self._nanopc_request = True

                self._set_state(
                    'WAIT_NANOPC_ACK'
                )

                return

            timeout = float(
                self.get_parameter(
                    'jetson_ack_timeout_sec'
                ).value
            )

            if state_age > timeout:

                self._set_state(
                    'ERROR_JETSON_TIMEOUT'
                )

            return

        if (
            self._sequence_state
            == 'WAIT_NANOPC_ACK'
        ):

            self._jetson_request = True
            self._nanopc_request = True

            if self._nanopc_ack:

                self._set_state(
                    'COMPLETE'
                )

                return

            timeout = float(
                self.get_parameter(
                    'nanopc_ack_timeout_sec'
                ).value
            )

            if state_age > timeout:

                self._set_state(
                    'ERROR_NANOPC_TIMEOUT'
                )

            return

        if self._sequence_state == 'COMPLETE':

            self._jetson_request = True
            self._nanopc_request = True

    def _update(self):

        now = time.monotonic()

        self._advance_sequence(
            now
        )

        shutdown_msg = Bool()
        shutdown_msg.data = (
            self._shutdown_latched
        )

        self._shutdown_pub.publish(
            shutdown_msg
        )

        inhibit_msg = Bool()
        inhibit_msg.data = (
            self._shutdown_latched
        )

        self._motion_pub.publish(
            inhibit_msg
        )

        jetson_msg = Bool()
        jetson_msg.data = (
            self._jetson_request
        )

        self._jetson_pub.publish(
            jetson_msg
        )

        nanopc_msg = Bool()
        nanopc_msg.data = (
            self._nanopc_request
        )

        self._nanopc_pub.publish(
            nanopc_msg
        )

        self._sequence += 1

        payload = {
            'schema_version': 2,
            'sequence': self._sequence,

            'shutdown_latched':
                self._shutdown_latched,

            'active_sources':
                sorted(
                    self._active_sources
                ),

            'sequence_state':
                self._sequence_state,

            'motion_inhibit_requested':
                self._shutdown_latched,

            'jetson_request':
                self._jetson_request,

            'jetson_ack':
                self._jetson_ack,

            'nanopc_request':
                self._nanopc_request,

            'nanopc_ack':
                self._nanopc_ack,

            'nanopc_is_last':
                True,

            'execution_enabled':
                False,

            'os_shutdown_executed':
                False,
        }

        status = String()

        status.data = json.dumps(
            payload,
            separators=(',', ':'),
        )

        self._status_pub.publish(
            status
        )


def main(args=None):

    rclpy.init(args=args)

    node = ShutdownCoordinatorNode()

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
