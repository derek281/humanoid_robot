import json
import time

import rclpy
from rclpy.node import Node

from std_msgs.msg import Bool
from std_msgs.msg import String


class VirtualShutdownAgentNode(Node):

    def __init__(self):
        super().__init__('virtual_shutdown_agent_node')

        self.declare_parameter(
            'target_name',
            'unknown',
        )

        self.declare_parameter(
            'request_topic',
            '/unused/shutdown_request',
        )

        self.declare_parameter(
            'ack_topic',
            '/unused/shutdown_ack',
        )

        self.declare_parameter(
            'status_topic',
            '/unused/shutdown_status',
        )

        self.declare_parameter(
            'ack_delay_sec',
            0.5,
        )

        self._target_name = str(
            self.get_parameter(
                'target_name'
            ).value
        )

        request_topic = str(
            self.get_parameter(
                'request_topic'
            ).value
        )

        ack_topic = str(
            self.get_parameter(
                'ack_topic'
            ).value
        )

        status_topic = str(
            self.get_parameter(
                'status_topic'
            ).value
        )

        self._ack_delay_sec = float(
            self.get_parameter(
                'ack_delay_sec'
            ).value
        )

        self._requested = False
        self._acknowledged = False
        self._request_since = None
        self._sequence = 0

        self._sub = self.create_subscription(
            Bool,
            request_topic,
            self._on_request,
            10,
        )

        self._ack_pub = self.create_publisher(
            Bool,
            ack_topic,
            10,
        )

        self._status_pub = self.create_publisher(
            String,
            status_topic,
            10,
        )

        self._timer = self.create_timer(
            0.1,
            self._update,
        )

        self.get_logger().info(
            f'Virtual shutdown agent started: '
            f'{self._target_name}'
        )

        self.get_logger().info(
            'Actual OS shutdown is disabled'
        )

    def _on_request(
        self,
        msg,
    ):

        requested = bool(
            msg.data
        )

        if requested and not self._requested:
            self._request_since = (
                time.monotonic()
            )

        if not requested:
            self._request_since = None
            self._acknowledged = False

        self._requested = requested

    def _update(self):

        now = time.monotonic()

        if (
            self._requested
            and not self._acknowledged
            and self._request_since is not None
        ):
            elapsed = (
                now
                - self._request_since
            )

            if elapsed >= self._ack_delay_sec:
                self._acknowledged = True

        ack = Bool()
        ack.data = self._acknowledged

        self._ack_pub.publish(
            ack
        )

        self._sequence += 1

        payload = {
            'schema_version': 1,
            'sequence': self._sequence,

            'node':
                self.get_fully_qualified_name(),

            'target':
                self._target_name,

            'shutdown_requested':
                self._requested,

            'shutdown_acknowledged':
                self._acknowledged,

            'virtual_backend':
                True,

            'os_shutdown_executed':
                False,
        }

        msg = String()

        msg.data = json.dumps(
            payload,
            separators=(',', ':'),
        )

        self._status_pub.publish(
            msg
        )


def main(args=None):

    rclpy.init(args=args)

    node = VirtualShutdownAgentNode()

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
