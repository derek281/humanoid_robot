"""Low-latency position-action state bridge."""

from __future__ import annotations

import json
import os
import queue
import tempfile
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
from std_msgs.msg import String


class PositionActionStateHttpForwarder(Node):

    ROS_TOPIC = (
        "/humanoid/motion/action/state"
    )

    HTTP_URL = (
        "http://127.0.0.1:8000"
        "/api/ros/position_action_state"
    )

    SNAPSHOT_PATH = (
        "/tmp/humanoid_dashboard/"
        "position_action_state.json"
    )


    def __init__(self):

        super().__init__(
            "dashboard_position_action_state_http_forwarder"
        )

        os.makedirs(
            os.path.dirname(
                self.SNAPSHOT_PATH
            ),
            exist_ok=True,
        )

        # Action states are low-rate, but keep several transitions.
        self._queue = queue.Queue(
            maxsize=16
        )

        self._stop_worker = threading.Event()
        self._last_error_time = 0.0

        self.create_subscription(
            String,
            self.ROS_TOPIC,
            self._state_callback,
            10,
        )

        self._worker = threading.Thread(
            target=self._http_worker,
            name="dashboard_action_http",
            daemon=True,
        )

        self._worker.start()

        self.get_logger().info(
            "Position-action LOW-LATENCY state bridge enabled"
        )

        self.get_logger().info(
            f"ros_topic={self.ROS_TOPIC}"
        )

        self.get_logger().info(
            f"snapshot={self.SNAPSHOT_PATH}"
        )


    def _write_snapshot(
        self,
        payload: dict,
    ):

        directory = os.path.dirname(
            self.SNAPSHOT_PATH
        )

        fd, temporary = tempfile.mkstemp(
            prefix=".position_action.",
            suffix=".tmp",
            dir=directory,
        )

        try:

            with os.fdopen(
                fd,
                "w",
                encoding="utf-8",
            ) as handle:

                json.dump(
                    payload,
                    handle,
                    separators=(",", ":"),
                )

                handle.flush()

            os.replace(
                temporary,
                self.SNAPSHOT_PATH,
            )

        finally:

            if os.path.exists(
                temporary
            ):
                os.unlink(
                    temporary
                )


    def _state_callback(
        self,
        message: String,
    ):

        try:
            payload = json.loads(
                message.data
            )

            if not isinstance(
                payload,
                dict,
            ):
                raise ValueError(
                    "position-action state must be JSON object"
                )

            # Critical:
            # persist immediately before any HTTP work.
            self._write_snapshot(
                payload
            )

            encoded = json.dumps(
                payload,
                separators=(",", ":"),
            ).encode(
                "utf-8"
            )

            try:
                self._queue.put_nowait(
                    encoded
                )

            except queue.Full:

                # Drop oldest state, preserve newest.
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    pass

                try:
                    self._queue.put_nowait(
                        encoded
                    )
                except queue.Full:
                    pass

        except Exception as exc:

            self.get_logger().error(
                "invalid position-action state: "
                +
                str(exc)
            )


    def _http_worker(self):

        while not self._stop_worker.is_set():

            try:
                encoded = self._queue.get(
                    timeout=0.10
                )

            except queue.Empty:
                continue

            request = urllib.request.Request(
                self.HTTP_URL,
                data=encoded,
                headers={
                    "Content-Type":
                        "application/json",
                },
                method="POST",
            )

            try:

                with urllib.request.urlopen(
                    request,
                    timeout=0.15,
                ) as response:

                    response.read(
                        64
                    )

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
                        "action-state HTTP slow; "
                        "local snapshot remains current: "
                        +
                        str(exc)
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
        PositionActionStateHttpForwarder()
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
