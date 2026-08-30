#!/usr/bin/env python3

import sys
import time

import rclpy
from rclpy.node import Node

from diagnostic_msgs.msg import DiagnosticArray


class BmsAcceptanceNode(Node):

    def __init__(self):
        super().__init__('bms_acceptance')

        self.declare_parameter(
            'summary_name',
            'layer02-11/bms/summary'
        )

        self.declare_parameter(
            'timeout_sec',
            30.0
        )

        self.declare_parameter(
            'required_consecutive_ok',
            5
        )

        self.summary_name = (
            self.get_parameter('summary_name')
            .get_parameter_value()
            .string_value
        )

        self.timeout_sec = float(
            self.get_parameter('timeout_sec').value
        )

        self.required_consecutive_ok = int(
            self.get_parameter(
                'required_consecutive_ok'
            ).value
        )

        self.start_time = time.monotonic()

        self.consecutive_ok = 0
        self.finished = False
        self.exit_code = 1

        self.subscription = self.create_subscription(
            DiagnosticArray,
            '/diagnostics',
            self.diagnostics_callback,
            10
        )

        self.timer = self.create_timer(
            0.1,
            self.check_timeout
        )

        self.get_logger().info(
            'Layer 02-11 BMS acceptance started: '
            f'summary={self.summary_name}, '
            f'required_ok={self.required_consecutive_ok}, '
            f'timeout={self.timeout_sec:.1f}s'
        )

    @staticmethod
    def level_to_int(level):
        if isinstance(level, (bytes, bytearray)):
            return level[0]

        return int(level)

    def diagnostics_callback(self, msg):

        if self.finished:
            return

        target = None

        for status in msg.status:
            if status.name == self.summary_name:
                target = status
                break

        if target is None:
            return

        level = self.level_to_int(target.level)

        if level == 0:

            self.consecutive_ok += 1

            self.get_logger().info(
                f'BMS OK '
                f'({self.consecutive_ok}/'
                f'{self.required_consecutive_ok})'
            )

            if (
                self.consecutive_ok >=
                self.required_consecutive_ok
            ):
                self.pass_acceptance()

        else:

            self.get_logger().warn(
                f'BMS diagnostic not OK: '
                f'level={level}, '
                f'message="{target.message}"'
            )

            self.consecutive_ok = 0

    def check_timeout(self):

        if self.finished:
            return

        elapsed = (
            time.monotonic() -
            self.start_time
        )

        if elapsed >= self.timeout_sec:
            self.fail_acceptance(
                'Timeout waiting for consecutive '
                'BMS OK diagnostics'
            )

    def pass_acceptance(self):

        if self.finished:
            return

        self.finished = True
        self.exit_code = 0

        self.get_logger().info(
            '====================================='
        )
        self.get_logger().info(
            'LAYER 02-11 BMS ACCEPTANCE: PASS'
        )
        self.get_logger().info(
            '====================================='
        )

        rclpy.shutdown()

    def fail_acceptance(self, reason):

        if self.finished:
            return

        self.finished = True
        self.exit_code = 1

        self.get_logger().error(
            '====================================='
        )
        self.get_logger().error(
            'LAYER 02-11 BMS ACCEPTANCE: FAIL'
        )
        self.get_logger().error(
            f'Reason: {reason}'
        )
        self.get_logger().error(
            '====================================='
        )

        rclpy.shutdown()


def main(args=None):

    rclpy.init(args=args)

    node = BmsAcceptanceNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass

    exit_code = node.exit_code

    node.destroy_node()

    if rclpy.ok():
        rclpy.shutdown()

    sys.exit(exit_code)


if __name__ == '__main__':
    main()
