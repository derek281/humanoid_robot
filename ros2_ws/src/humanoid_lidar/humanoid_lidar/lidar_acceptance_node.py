#!/usr/bin/env python3

import sys
import time

import rclpy
from rclpy.node import Node

from diagnostic_msgs.msg import DiagnosticArray
from diagnostic_msgs.msg import DiagnosticStatus


class LidarAcceptanceNode(Node):

    def __init__(self):
        super().__init__('lidar_acceptance_node')

        self.declare_parameter(
            'required_consecutive_ok',
            5
        )

        self.declare_parameter(
            'timeout_sec',
            15.0
        )

        self.required_consecutive_ok = int(
            self.get_parameter(
                'required_consecutive_ok'
            ).value
        )

        self.timeout_sec = float(
            self.get_parameter(
                'timeout_sec'
            ).value
        )

        self.consecutive_ok = 0

        self.start_time = time.monotonic()

        self.finished = False
        self.result_code = 1

        self.subscription = self.create_subscription(
            DiagnosticArray,
            '/diagnostics',
            self.diagnostics_callback,
            10
        )

        self.timer = self.create_timer(
            0.1,
            self.timeout_callback
        )

        self.get_logger().info(
            'Layer 02-04 acceptance started: '
            f'require {self.required_consecutive_ok} '
            'consecutive OK summaries'
        )

    def diagnostics_callback(
        self,
        msg: DiagnosticArray
    ):

        if self.finished:
            return

        for status in msg.status:

            if status.name != 'layer02-04/lidar/summary':
                continue

            if status.level == DiagnosticStatus.OK:

                self.consecutive_ok += 1

                self.get_logger().info(
                    'LiDAR acceptance OK '
                    f'{self.consecutive_ok}/'
                    f'{self.required_consecutive_ok}'
                )

                if (
                    self.consecutive_ok
                    >= self.required_consecutive_ok
                ):

                    self.get_logger().info(
                        'LAYER 02-04 VIRTUAL ACCEPTANCE: PASS'
                    )

                    self.finished = True
                    self.result_code = 0

            else:

                if self.consecutive_ok != 0:
                    self.get_logger().warning(
                        'Healthy sequence reset'
                    )

                self.consecutive_ok = 0

                self.get_logger().warning(
                    f'LiDAR not healthy: {status.message}'
                )

    def timeout_callback(self):

        if self.finished:
            return

        elapsed = (
            time.monotonic()
            - self.start_time
        )

        if elapsed >= self.timeout_sec:

            self.get_logger().error(
                'LAYER 02-04 VIRTUAL ACCEPTANCE: FAIL '
                f'(timeout after {elapsed:.1f}s)'
            )

            self.finished = True
            self.result_code = 1


def main(args=None):

    rclpy.init(args=args)

    node = LidarAcceptanceNode()

    try:

        while (
            rclpy.ok()
            and not node.finished
        ):
            rclpy.spin_once(
                node,
                timeout_sec=0.1
            )

        result = node.result_code

    except KeyboardInterrupt:
        result = 130

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

    sys.exit(result)


if __name__ == '__main__':
    main()
