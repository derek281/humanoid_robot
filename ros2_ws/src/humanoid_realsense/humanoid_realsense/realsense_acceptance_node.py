#!/usr/bin/env python3
"""Deterministic Layer 02-03 acceptance gate.

Subscribes to the project-owned supervisor summary on /diagnostics and exits 0
only after a configurable number of consecutive OK samples. It intentionally
does not claim physical depth-quality qualification; that requires a real
target/test setup.
"""

import time

import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus
from rclpy.node import Node


class RealsenseAcceptance(Node):
    def __init__(self) -> None:
        super().__init__('realsense_acceptance_node')

        self.declare_parameter(
            'summary_name',
            'layer02-03/realsense/summary'
        )
        self.declare_parameter('timeout_sec', 30.0)
        self.declare_parameter('required_consecutive_ok', 5)

        self.summary_name = str(
            self.get_parameter('summary_name').value
        )
        self.timeout_sec = float(
            self.get_parameter('timeout_sec').value
        )
        self.required_consecutive_ok = int(
            self.get_parameter('required_consecutive_ok').value
        )

        self.started = time.monotonic()
        self.consecutive_ok = 0
        self.last_message = 'no supervisor summary received'

        self.exit_code = 2
        self.done = False

        self.create_subscription(
            DiagnosticArray,
            '/diagnostics',
            self._diagnostics_cb,
            20,
        )

        self.create_timer(0.2, self._tick)

        self.get_logger().info(
            'Layer 02-03 acceptance started: '
            f'need {self.required_consecutive_ok} '
            'consecutive OK summaries.'
        )

    def _diagnostics_cb(self, msg: DiagnosticArray) -> None:
        if self.done:
            return

        for status in msg.status:
            if status.name != self.summary_name:
                continue

            self.last_message = status.message

            if status.level == DiagnosticStatus.OK:
                self.consecutive_ok += 1
            else:
                self.consecutive_ok = 0

            return

    def _tick(self) -> None:
        if self.done:
            return

        if self.consecutive_ok >= self.required_consecutive_ok:
            self.get_logger().info(
                'LAYER 02-03 RUNTIME ACCEPTANCE: PASS'
            )
            self.exit_code = 0
            self.done = True
            return

        if time.monotonic() - self.started >= self.timeout_sec:
            self.get_logger().error(
                'LAYER 02-03 RUNTIME ACCEPTANCE: FAIL — '
                + self.last_message
            )
            self.exit_code = 2
            self.done = True


def main(args=None) -> None:
    rclpy.init(args=args)
    node = RealsenseAcceptance()

    try:
        while rclpy.ok() and not node.done:
            rclpy.spin_once(node, timeout_sec=0.1)

    except KeyboardInterrupt:
        node.exit_code = 130

    finally:
        code = node.exit_code
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

    raise SystemExit(code)


if __name__ == '__main__':
    main()
