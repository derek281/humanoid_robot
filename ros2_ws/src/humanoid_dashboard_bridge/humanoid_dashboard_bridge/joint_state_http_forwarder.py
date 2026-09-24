#!/usr/bin/env python3

from __future__ import annotations

import json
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

        self._latest_msg = None

        # ONE pending sample only.
        #
        # If HTTP is slow we do NOT queue old robot states.
        # The newest state replaces the old pending state.
        self._send_queue = queue.Queue(
            maxsize=1
        )

        self._stop_worker = threading.Event()

        self._last_error_time = 0.0
        self._first_success_logged = False

        self.create_subscription(
            JointState,
            topic,
            self._on_joint_states,
            10,
        )

        self.create_timer(
            1.0 / rate_hz,
            self._queue_latest,
        )

        self._worker = threading.Thread(
            target=self._http_worker,
            name="dashboard_joint_http",
            daemon=True,
        )

        self._worker.start()

        self.get_logger().info(
            "Dashboard joint-state LOW-LATENCY forwarder started"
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

        self.get_logger().info(
            "transport_policy=LATEST_ONLY_NONBLOCKING"
        )


    def _on_joint_states(
        self,
        msg: JointState,
    ):
        # Never perform HTTP here.
        self._latest_msg = msg


    def _queue_latest(self):
        msg = self._latest_msg

        if msg is None:
            return

        payload = {
            "name":
                list(
                    msg.name
                ),

            "position":
                [
                    float(value)
                    for value
                    in msg.position
                ],

            "velocity":
                [
                    float(value)
                    for value
                    in msg.velocity
                ],

            "effort":
                [
                    float(value)
                    for value
                    in msg.effort
                ],
        }

        body = json.dumps(
            payload,
            separators=(",", ":"),
        ).encode(
            "utf-8"
        )

        # Latest-data policy.
        #
        # If one stale payload is waiting,
        # remove it and replace it.
        try:
            self._send_queue.put_nowait(
                body
            )

        except queue.Full:

            try:
                self._send_queue.get_nowait()
            except queue.Empty:
                pass

            try:
                self._send_queue.put_nowait(
                    body
                )
            except queue.Full:
                pass


    def _http_worker(self):
        while not self._stop_worker.is_set():

            try:
                body = self._send_queue.get(
                    timeout=0.10
                )

            except queue.Empty:
                continue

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

                    # Important:
                    # HTTP cannot stall the ROS executor.
                    timeout=0.15,
                ) as response:

                    response.read(
                        64
                    )

                if not self._first_success_logged:

                    self.get_logger().info(
                        "First low-latency /joint_states "
                        "sample delivered"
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
                    -
                    self._last_error_time
                    >= 2.0
                ):
                    self.get_logger().warning(
                        "Dashboard backend HTTP slow/unavailable; "
                        "dropping stale samples: "
                        f"{exc}"
                    )

                    self._last_error_time = now


    def stop_worker(self):
        self._stop_worker.set()

        if self._worker.is_alive():
            self._worker.join(
                timeout=0.5
            )


def main(args=None):

    rclpy.init(
        args=args
    )

    node = (
        DashboardJointStateHttpForwarder()
    )

    try:
        _safe_rclpy_spin(
            node
        )

    except KeyboardInterrupt:
        pass

    finally:
        node.stop_worker()
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
