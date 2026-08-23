#!/usr/bin/env python3

"""Check that Gazebo sensor messages use the /clock time domain."""

from __future__ import annotations

import sys
import time
from typing import Dict, Optional

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data

from nav_msgs.msg import Odometry
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import CameraInfo, Image, Imu, LaserScan

def stamp_to_seconds(stamp) -> float:
    """Convert builtin_interfaces/Time to floating-point seconds."""
    return float(stamp.sec) + float(stamp.nanosec) * 1.0e-9

class SimulationTimestampChecker(Node):
    """Collect /clock and message-header timestamps."""

    def __init__(self) -> None:
        super().__init__("simulation_timestamp_checker")

        self.clock_seconds: Optional[float] = None
        self.stamps: Dict[str, float] = {}

        self.create_subscription(
            Clock,
            "/clock",
            self.clock_callback,
            qos_profile_sensor_data,
        )

        self.create_subscription(
            LaserScan,
            "/lidar/scan",
            lambda msg: self.record_header("/lidar/scan", msg),
            qos_profile_sensor_data,
        )

        self.create_subscription(
            Imu,
            "/imu/data",
            lambda msg: self.record_header("/imu/data", msg),
            qos_profile_sensor_data,
        )

        self.create_subscription(
            Odometry,
            "/odom",
            lambda msg: self.record_header("/odom", msg),
            qos_profile_sensor_data,
        )

        self.create_subscription(
            Image,
            "/camera/color/image_raw",
            lambda msg: self.record_header(
                "/camera/color/image_raw",
                msg,
            ),
            qos_profile_sensor_data,
        )

        self.create_subscription(
            CameraInfo,
            "/camera/color/camera_info",
            lambda msg: self.record_header(
                "/camera/color/camera_info",
                msg,
            ),
            qos_profile_sensor_data,
        )

        self.create_subscription(
            Image,
            "/camera/depth/image_raw",
            lambda msg: self.record_header(
                "/camera/depth/image_raw",
                msg,
            ),
            qos_profile_sensor_data,
        )

        self.create_subscription(
            CameraInfo,
            "/camera/depth/camera_info",
            lambda msg: self.record_header(
                "/camera/depth/camera_info",
                msg,
            ),
            qos_profile_sensor_data,
        )

    def clock_callback(self, msg: Clock) -> None:
        self.clock_seconds = stamp_to_seconds(msg.clock)

    def record_header(self, topic: str, msg) -> None:
        self.stamps[topic] = stamp_to_seconds(msg.header.stamp)

def main() -> int:
    rclpy.init()

    node = SimulationTimestampChecker()

    expected_topics = {
        "/lidar/scan",
        "/imu/data",
        "/odom",
        "/camera/color/image_raw",
        "/camera/color/camera_info",
        "/camera/depth/image_raw",
        "/camera/depth/camera_info",
    }

    timeout_seconds = 20.0
    deadline = time.monotonic() + timeout_seconds

    try:
        while time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.1)

            if (
                node.clock_seconds is not None
                and expected_topics.issubset(node.stamps.keys())
            ):
                break

        print()
        print("============================================================")
        print("Gazebo simulation timestamp check")
        print("============================================================")

        if node.clock_seconds is None:
            print("[FAIL] No /clock message was received.")
            return 1

        print(f"/clock: {node.clock_seconds:.9f} seconds")
        print()

        missing_topics = expected_topics - node.stamps.keys()

        for topic in sorted(missing_topics):
            print(f"[FAIL] No timestamp received from {topic}")

        failures = len(missing_topics)

        # A small delay is normal because messages arrive at
        # different rates. A two-second limit clearly distinguishes
        # simulation time from Unix system time.
        maximum_difference = 2.0

        for topic in sorted(node.stamps):
            message_time = node.stamps[topic]
            difference = abs(node.clock_seconds - message_time)

            if message_time <= 0.0:
                status = "FAIL"
                failures += 1
            elif difference > maximum_difference:
                status = "FAIL"
                failures += 1
            else:
                status = "PASS"

            print(
                f"[{status}] {topic}\n"
                f"       stamp:      {message_time:.9f}\n"
                f"       clock diff: {difference:.6f} seconds"
            )

        print()
        print("============================================================")

        if failures == 0:
            print(
                "[SUCCESS] All simulated messages use the "
                "/clock time domain."
            )
            return 0

        print(f"[FAILED] Timestamp failures: {failures}")
        return 1

    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == "__main__":
    sys.exit(main())
