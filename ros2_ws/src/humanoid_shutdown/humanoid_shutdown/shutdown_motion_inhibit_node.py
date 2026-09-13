import json

import rclpy
from rclpy.node import Node

from std_msgs.msg import Bool
from std_msgs.msg import String


class ShutdownMotionInhibitNode(Node):

    def __init__(self):

        super().__init__(
            'shutdown_motion_inhibit_node'
        )

        self._request_received = False
        self._motion_inhibit = False
        self._sequence = 0

        self._sub = self.create_subscription(
            Bool,
            '/humanoid/system/motion_inhibit_request',
            self._request_callback,
            10,
        )

        self._status_pub = self.create_publisher(
            String,
            '/humanoid/safety/shutdown_inhibit_status',
            10,
        )

        self._timer = self.create_timer(
            0.1,
            self._publish_status,
        )

        self.get_logger().info(
            'Layer 02-13 shutdown motion inhibit node started'
        )

    def _request_callback(
        self,
        msg,
    ):

        self._request_received = True
        self._motion_inhibit = bool(
            msg.data
        )

    def _publish_status(self):

        self._sequence += 1

        if not self._request_received:

            state = 'UNKNOWN'
            motion_allowed = False

        elif self._motion_inhibit:

            state = 'INHIBITED'
            motion_allowed = False

        else:

            state = 'CLEAR'
            motion_allowed = True

        payload = {
            'schema_version': 1,
            'sequence': self._sequence,

            'node':
                '/shutdown_motion_inhibit_node',

            'state':
                state,

            'request_received':
                self._request_received,

            'shutdown_motion_inhibit':
                self._motion_inhibit,

            'motion_allowed':
                motion_allowed,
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

    node = ShutdownMotionInhibitNode()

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
