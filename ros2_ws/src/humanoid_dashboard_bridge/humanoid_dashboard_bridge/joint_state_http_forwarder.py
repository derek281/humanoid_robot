#!/usr/bin/env python3

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

import rclpy

from rclpy.node import Node

from sensor_msgs.msg import JointState


class DashboardJointStateHttpForwarder(Node):

    def __init__(self):
        super().__init__(
            "dashboard_joint_state_http_forwarder"
        )

        self.declare_parameter(
            "joint_states_topic",
            "/joint_states",
        )

        self.declare_parameter(
            "backend_url",
            "http://127.0.0.1:8000/api/ros/joint_states",
        )

        self.declare_parameter(
            "dashboard_rate_hz",
            20.0,
        )

        self._latest_msg = None
        self._last_error_time = 0.0
        self._first_success_logged = False

        topic = str(
            self.get_parameter(
                "joint_states_topic"
            ).value
        )

        self._backend_url = str(
            self.get_parameter(
                "backend_url"
            ).value
        )

        rate_hz = float(
            self.get_parameter(
                "dashboard_rate_hz"
            ).value
        )

        if rate_hz <= 0.0:
            raise RuntimeError(
                "dashboard_rate_hz must be > 0"
            )

        self.create_subscription(
            JointState,
            topic,
            self._on_joint_states,
            10,
        )

        self.create_timer(
            1.0 / rate_hz,
            self._send_latest,
        )

        self.get_logger().info(
            "Dashboard joint-state forwarder started"
        )

        self.get_logger().info(
            f"input topic: {topic}"
        )

        self.get_logger().info(
            f"backend: {self._backend_url}"
        )

        self.get_logger().info(
            f"output rate: {rate_hz:.1f} Hz"
        )

    def _on_joint_states(
        self,
        msg: JointState,
    ):
        self._latest_msg = msg

    def _send_latest(self):
        msg = self._latest_msg

        if msg is None:
            return

        payload = {
            "name": list(
                msg.name
            ),
            "position": [
                float(value)
                for value in msg.position
            ],
            "velocity": [
                float(value)
                for value in msg.velocity
            ],
            "effort": [
                float(value)
                for value in msg.effort
            ],
        }

        body = json.dumps(
            payload,
            separators=(",", ":"),
        ).encode("utf-8")

        request = urllib.request.Request(
            self._backend_url,
            data=body,
            headers={
                "Content-Type":
                    "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(
                request,
                timeout=0.20,
            ) as response:
                response.read()

            if not self._first_success_logged:
                self.get_logger().info(
                    "First /joint_states sample "
                    "delivered successfully"
                )

                self._first_success_logged = True

        except (
            urllib.error.URLError,
            TimeoutError,
            OSError,
        ) as exc:
            now = time.monotonic()

            if (
                now
                - self._last_error_time
                >= 2.0
            ):
                self.get_logger().warning(
                    "Dashboard backend unavailable: "
                    f"{exc}"
                )

                self._last_error_time = now


def main(args=None):
    rclpy.init(
        args=args
    )

    node = (
        DashboardJointStateHttpForwarder()
    )

    try:
        rclpy.spin(
            node
        )

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
