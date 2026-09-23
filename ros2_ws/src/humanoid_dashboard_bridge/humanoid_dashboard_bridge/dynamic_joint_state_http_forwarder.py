#!/usr/bin/env python3
"""Dashboard-only ENCOS auxiliary telemetry forwarder."""

from __future__ import annotations

import json
import math
import queue
import threading
import time
import urllib.error
import urllib.request

import rclpy
from rclpy.executors import ExternalShutdownException


def _safe_rclpy_spin(*args, **kwargs):
    """
    Spin until normal ROS shutdown.

    Ctrl+C may invalidate the rclpy context before spin()
    returns.  That is a normal shutdown condition and must
    not be printed as a traceback.
    """
    try:
        return rclpy.spin(
            *args,
            **kwargs,
        )

    except (
        KeyboardInterrupt,
        ExternalShutdownException,
    ):
        return None


from control_msgs.msg import DynamicJointState
from rclpy.node import Node


class DashboardDynamicJointStateHttpForwarder(Node):

    def __init__(self) -> None:

        super().__init__(
            "dashboard_dynamic_joint_state_http_forwarder"
        )

        self.declare_parameter(
            "dynamic_joint_states_topic",
            "/dynamic_joint_states",
        )

        self.declare_parameter(
            "backend_url",
            (
                "http://127.0.0.1:8000"
                "/api/ros/dynamic_joint_states"
            ),
        )

        self.declare_parameter(
            "dashboard_rate_hz",
            10.0,
        )

        topic = str(
            self.get_parameter(
                "dynamic_joint_states_topic"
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

        self._latest = None
        self._queue = queue.Queue(maxsize=1)
        self._stop_worker = threading.Event()
        self._first_success_logged = False
        self._last_error_time = 0.0

        self.create_subscription(
            DynamicJointState,
            topic,
            self._on_dynamic_joint_states,
            10,
        )

        self.create_timer(
            1.0 / rate_hz,
            self._queue_latest,
        )

        self._worker = threading.Thread(
            target=self._http_worker,
            name="dashboard_dynamic_joint_http",
            daemon=True,
        )

        self._worker.start()

        self.get_logger().info(
            "Dashboard ENCOS auxiliary telemetry forwarder started"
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

    @staticmethod
    def _finite_or_none(value):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None

        if not math.isfinite(number):
            return None

        return number

    def _on_dynamic_joint_states(
        self,
        message: DynamicJointState,
    ) -> None:

        payload = {
            "name": [],
            "current": [],
            "estimated_torque": [],
            "motor_temperature": [],
            "mos_temperature": [],
        }

        for joint_name, interface_values in zip(
            message.joint_names,
            message.interface_values,
        ):

            values = {
                interface_name:
                    self._finite_or_none(value)
                for interface_name, value in zip(
                    interface_values.interface_names,
                    interface_values.values,
                )
            }

            payload["name"].append(
                str(joint_name)
            )

            payload["current"].append(
                values.get("current")
            )

            payload["estimated_torque"].append(
                values.get("estimated_torque")
            )

            payload["motor_temperature"].append(
                values.get("motor_temperature")
            )

            payload["mos_temperature"].append(
                values.get("mos_temperature")
            )

        self._latest = payload

    def _queue_latest(self) -> None:

        payload = self._latest

        if payload is None:
            return

        try:
            self._queue.put_nowait(
                payload
            )

        except queue.Full:

            try:
                self._queue.get_nowait()
            except queue.Empty:
                pass

            try:
                self._queue.put_nowait(
                    payload
                )
            except queue.Full:
                pass

    def _http_worker(self) -> None:

        while not self._stop_worker.is_set():

            try:
                payload = self._queue.get(
                    timeout=0.2
                )

            except queue.Empty:
                continue

            try:
                body = json.dumps(
                    payload,
                    separators=(",", ":"),
                    allow_nan=False,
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

                with urllib.request.urlopen(
                    request,
                    timeout=0.50,
                ) as response:
                    response.read()

                if not self._first_success_logged:
                    self.get_logger().info(
                        "First /dynamic_joint_states "
                        "sample delivered successfully"
                    )

                    self._first_success_logged = True

            except (
                urllib.error.URLError,
                TimeoutError,
                OSError,
                ValueError,
            ) as exc:

                now = time.monotonic()

                if (
                    now
                    - self._last_error_time
                    >= 2.0
                ):
                    self.get_logger().warning(
                        "Dashboard auxiliary backend unavailable: "
                        + str(exc)
                    )

                    self._last_error_time = now

    def destroy_node(self):

        self._stop_worker.set()

        return super().destroy_node()


def main(args=None) -> None:

    rclpy.init(
        args=args
    )

    node = (
        DashboardDynamicJointStateHttpForwarder()
    )

    try:
        _safe_rclpy_spin(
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
