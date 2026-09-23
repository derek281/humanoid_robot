#!/usr/bin/env python3

from __future__ import annotations

from collections import deque
import json
import os
from pathlib import Path
import time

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
from rclpy.qos import qos_profile_sensor_data

from sensor_msgs.msg import (
    Image,
    Imu,
    JointState,
    LaserScan,
)


OUTPUT_DIR = Path(
    "/tmp/humanoid_dashboard"
)

OUTPUT_PATH = (
    OUTPUT_DIR
    /
    "publish_rates.json"
)


TOPICS = {
    "realsense": (
        "/perception/debug_image",
        Image,
    ),

    "lidar": (
        "/lidar/scan",
        LaserScan,
    ),

    "imu": (
        "/pelvis_imu_broadcaster/imu",
        Imu,
    ),

    "joint": (
        "/joint_states",
        JointState,
    ),
}


class PublishRateSnapshotBridge(Node):

    def __init__(self):

        super().__init__(
            "dashboard_publish_rate_snapshot_bridge"
        )

        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.declare_parameter(
            "offline_timeout_sec",
            2.0,
        )

        self.declare_parameter(
            "status_publish_rate_hz",
            5.0,
        )

        self.offline_timeout_sec = float(
            self.get_parameter(
                "offline_timeout_sec"
            ).value
        )

        status_publish_rate_hz = float(
            self.get_parameter(
                "status_publish_rate_hz"
            ).value
        )


        self.receipt_times = {
            key:
                deque(
                    maxlen=100
                )
            for key in TOPICS
        }


        self.last_received = {
            key:
                None
            for key in TOPICS
        }


        self.message_count = {
            key:
                0
            for key in TOPICS
        }


        self._rate_subscriptions = []


        for (
            key,
            (
                topic,
                message_type,
            ),
        ) in TOPICS.items():

            subscription = (
                self.create_subscription(
                    message_type,
                    topic,
                    lambda msg, sensor_key=key:
                        self._message_received(
                            sensor_key
                        ),
                    qos_profile_sensor_data,
                )
            )

            self._rate_subscriptions.append(
                subscription
            )

            self.get_logger().info(
                f"Monitor {key}: {topic}"
            )


        period = (
            1.0
            /
            max(
                0.5,
                status_publish_rate_hz,
            )
        )


        self.timer = (
            self.create_timer(
                period,
                self._write_status,
            )
        )


        self.get_logger().info(
            "Dashboard ROS publish-rate monitor started"
        )


    def _message_received(
        self,
        key: str,
    ):

        now = (
            time.monotonic()
        )

        self.receipt_times[
            key
        ].append(
            now
        )

        self.last_received[
            key
        ] = now

        self.message_count[
            key
        ] += 1


    def _rate_hz(
        self,
        key: str,
    ) -> float:

        samples = (
            self.receipt_times[
                key
            ]
        )

        if len(
            samples
        ) < 2:

            return 0.0


        duration = (
            samples[-1]
            -
            samples[0]
        )


        if duration <= 0.0:

            return 0.0


        return (
            len(samples)
            -
            1
        ) / duration


    def _topic_status(
        self,
        key: str,
        now: float,
    ):

        topic = (
            TOPICS[
                key
            ][0]
        )

        last = (
            self.last_received[
                key
            ]
        )


        if last is None:

            return {
                "topic":
                    topic,

                "online":
                    False,

                "rate_hz":
                    0.0,

                "age_sec":
                    None,

                "message_count":
                    self.message_count[
                        key
                    ],
            }


        age_sec = (
            now
            -
            last
        )


        online = (
            age_sec
            <=
            self.offline_timeout_sec
        )


        return {
            "topic":
                topic,

            "online":
                online,

            "rate_hz":
                (
                    self._rate_hz(
                        key
                    )
                    if online
                    else
                    0.0
                ),

            "age_sec":
                age_sec,

            "message_count":
                self.message_count[
                    key
                ],
        }


    def _write_status(self):

        now_monotonic = (
            time.monotonic()
        )


        payload = {
            "schema_version":
                "humanoid.dashboard.publish_rates.v1",

            "timestamp_unix":
                time.time(),

            "offline_timeout_sec":
                self.offline_timeout_sec,

            "items": {
                key:
                    self._topic_status(
                        key,
                        now_monotonic,
                    )
                for key in TOPICS
            },
        }


        temporary = (
            OUTPUT_PATH.with_suffix(
                ".json.tmp"
            )
        )


        temporary.write_text(
            json.dumps(
                payload,
                indent=2,
            )
            +
            "\n"
        )


        os.replace(
            temporary,
            OUTPUT_PATH,
        )


def main(args=None):

    rclpy.init(
        args=args
    )

    node = (
        PublishRateSnapshotBridge()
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
