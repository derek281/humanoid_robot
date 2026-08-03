#!/usr/bin/env python3

"""
Deterministic nominal standing-state source for Layer 03-04.29.

Published interfaces:
- /clock
- /joint_states
- /pelvis_imu_broadcaster/imu

This source publishes state only. It does not publish commands, create a
controller manager, activate controllers, or provide actuator authority.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import rclpy
from builtin_interfaces.msg import Time as TimeMessage
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
    qos_profile_sensor_data,
)
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import Imu, JointState


GRAVITY_MPS2 = 9.80665


def read_required_joint_names(config_path: Path) -> list[str]:
    """Read required_joint_names without adding a YAML dependency."""

    lines = config_path.read_text(
        encoding="utf-8"
    ).splitlines()

    collecting = False
    names: list[str] = []

    for raw_line in lines:
        stripped = raw_line.strip()

        if stripped == "required_joint_names:":
            if collecting:
                raise ValueError(
                    "required_joint_names occurs more than once"
                )

            collecting = True
            continue

        if not collecting:
            continue

        if not stripped:
            continue

        if stripped.startswith("- "):
            name = stripped[2:].strip()

            if not name:
                raise ValueError(
                    "empty joint name in required_joint_names"
                )

            names.append(name)
            continue

        if names:
            break

    if len(names) != 25:
        raise ValueError(
            "expected exactly 25 required joints, "
            f"received {len(names)}"
        )

    if len(set(names)) != len(names):
        raise ValueError(
            "required_joint_names contains duplicates"
        )

    return names


def time_message_from_ns(stamp_ns: int) -> TimeMessage:
    """Convert an integer nanosecond timestamp to a ROS Time message."""

    message = TimeMessage()
    message.sec = stamp_ns // 1_000_000_000
    message.nanosec = stamp_ns % 1_000_000_000

    return message


class DeterministicStandingSource(Node):
    """Publish one deterministic stationary robot-state stream."""

    def __init__(
        self,
        joint_names: list[str],
        rate_hz: float,
    ) -> None:
        super().__init__(
            "deterministic_standing_source"
        )

        if not math.isfinite(rate_hz) or rate_hz <= 0.0:
            raise ValueError(
                "rate_hz must be finite and positive"
            )

        nominal_tick = 1_000_000_000.0 / rate_hz
        tick_ns = int(round(nominal_tick))

        if abs(nominal_tick - tick_ns) > 1.0e-6:
            raise ValueError(
                "rate_hz must produce an integral "
                "nanosecond period"
            )

        self._joint_names = tuple(joint_names)
        self._tick_ns = tick_ns

        # Start above zero because zero timestamps are commonly treated as
        # unstamped or invalid by validation pipelines.
        self._next_stamp_ns = 1_000_000_000

        clock_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )

        self._clock_publisher = self.create_publisher(
            Clock,
            "/clock",
            clock_qos,
        )

        self._joint_publisher = self.create_publisher(
            JointState,
            "/joint_states",
            qos_profile_sensor_data,
        )

        self._imu_publisher = self.create_publisher(
            Imu,
            "/pelvis_imu_broadcaster/imu",
            qos_profile_sensor_data,
        )

        self._timer = self.create_timer(
            1.0 / rate_hz,
            self._publish_sample,
        )

        print(
            "DETERMINISTIC_STANDING_SOURCE_READY "
            f"joint_count={len(self._joint_names)} "
            f"rate_hz={rate_hz:.3f} "
            f"tick_ns={self._tick_ns}",
            flush=True,
        )

    def _publish_sample(self) -> None:
        stamp_ns = self._next_stamp_ns
        stamp = time_message_from_ns(stamp_ns)

        clock_message = Clock()
        clock_message.clock = stamp

        joint_message = JointState()
        joint_message.header.stamp = stamp
        joint_message.name = list(self._joint_names)
        joint_message.position = [
            0.0
            for _ in self._joint_names
        ]
        joint_message.velocity = [
            0.0
            for _ in self._joint_names
        ]
        joint_message.effort = [
            0.0
            for _ in self._joint_names
        ]

        imu_message = Imu()
        imu_message.header.stamp = stamp
        imu_message.header.frame_id = "pelvis_link"

        imu_message.orientation.x = 0.0
        imu_message.orientation.y = 0.0
        imu_message.orientation.z = 0.0
        imu_message.orientation.w = 1.0

        imu_message.angular_velocity.x = 0.0
        imu_message.angular_velocity.y = 0.0
        imu_message.angular_velocity.z = 0.0

        imu_message.linear_acceleration.x = 0.0
        imu_message.linear_acceleration.y = 0.0
        imu_message.linear_acceleration.z = GRAVITY_MPS2

        imu_message.orientation_covariance = [
            1.0e-6, 0.0, 0.0,
            0.0, 1.0e-6, 0.0,
            0.0, 0.0, 1.0e-6,
        ]

        imu_message.angular_velocity_covariance = [
            1.0e-8, 0.0, 0.0,
            0.0, 1.0e-8, 0.0,
            0.0, 0.0, 1.0e-8,
        ]

        imu_message.linear_acceleration_covariance = [
            1.0e-6, 0.0, 0.0,
            0.0, 1.0e-6, 0.0,
            0.0, 0.0, 1.0e-6,
        ]

        # Publish clock first so consumers can interpret the state messages
        # against the corresponding simulation time.
        self._clock_publisher.publish(clock_message)
        self._joint_publisher.publish(joint_message)
        self._imu_publisher.publish(imu_message)

        self._next_stamp_ns += self._tick_ns


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Publish deterministic stationary raw robot state"
        )
    )

    parser.add_argument(
        "--run-source",
        action="store_true",
        required=True,
    )

    parser.add_argument(
        "--config",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--rate-hz",
        type=float,
        default=100.0,
    )

    return parser.parse_args()


def main() -> int:
    arguments = parse_arguments()

    try:
        joint_names = read_required_joint_names(
            arguments.config
        )
    except Exception as exc:
        print(
            f"FAIL: source configuration: "
            f"{type(exc).__name__}: {exc}",
            flush=True,
        )
        return 1

    rclpy.init()

    node: DeterministicStandingSource | None = None

    try:
        node = DeterministicStandingSource(
            joint_names,
            arguments.rate_hz,
        )

        rclpy.spin(node)

    except (KeyboardInterrupt, ExternalShutdownException):
        pass

    finally:
        if node is not None:
            node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
