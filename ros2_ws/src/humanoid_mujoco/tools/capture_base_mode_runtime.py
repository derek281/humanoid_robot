#!/usr/bin/env python3

"""Capture one floating-base or fixed-base ROS runtime signature.

Usage
-----
capture_base_mode_runtime.py floating
capture_base_mode_runtime.py fixed

This validator is read-only and sends no actuator command.
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
import time
from pathlib import Path

import rclpy
from geometry_msgs.msg import WrenchStamped
from nav_msgs.msg import Odometry
from rclpy.node import Node
from sensor_msgs.msg import Imu
from sensor_msgs.msg import JointState


VALID_MODES = {
    "floating",
    "fixed",
}

REQUIRED_TOPICS = {
    "/clock",
    "/joint_states",
    "/dynamic_joint_states",
    "/mujoco_actuators_states",
    "/simulator/floating_base_state",
    "/pelvis_imu_broadcaster/imu",
    "/left_foot_ft_broadcaster/wrench",
    "/right_foot_ft_broadcaster/wrench",
    "/left_foot/force_z",
    "/right_foot/force_z",
    "/left_foot/contact",
    "/right_foot/contact",
    "/foot_contact_state",
}

EXPECTED_CONTROLLER_STATES = {
    "joint_state_broadcaster": "active",
    "safe_effort_controller": "inactive",
    "pelvis_imu_broadcaster": "active",
    "left_foot_ft_broadcaster": "active",
    "right_foot_ft_broadcaster": "active",
}


def finite(
    values: list[float],
) -> bool:
    """Return True when all values are finite."""

    return all(
        math.isfinite(float(value))
        for value in values
    )


def quaternion_angle(
    first: list[float],
    second: list[float],
) -> float:
    """Return angular distance between two xyzw quaternions."""

    first_norm = math.sqrt(
        sum(value * value for value in first)
    )

    second_norm = math.sqrt(
        sum(value * value for value in second)
    )

    if (
        first_norm <= 0.0
        or second_norm <= 0.0
    ):
        return float("inf")

    dot_product = abs(
        sum(
            first_value
            * second_value
            for first_value, second_value
            in zip(first, second)
        )
        / (
            first_norm
            * second_norm
        )
    )

    dot_product = min(
        1.0,
        max(-1.0, dot_product),
    )

    return float(
        2.0 * math.acos(dot_product)
    )


def run_command(
    command: list[str],
) -> str:
    """Run one bounded read-only ROS command."""

    result = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        timeout=15.0,
    )

    return result.stdout


def controller_states() -> dict[str, str]:
    """Parse ros2 control list_controllers."""

    output = run_command(
        [
            "ros2",
            "control",
            "list_controllers",
            "--controller-manager",
            "/controller_manager",
        ]
    )

    states: dict[str, str] = {}

    for line in output.splitlines():
        fields = line.split()

        if len(fields) >= 3:
            states[fields[0]] = fields[-1]

    return states


def unclaimed_effort_count() -> int:
    """Count unclaimed effort command interfaces."""

    output = run_command(
        [
            "ros2",
            "control",
            "list_hardware_interfaces",
            "--controller-manager",
            "/controller_manager",
        ]
    )

    return sum(
        1
        for line in output.splitlines()
        if (
            "/effort" in line
            and "[unclaimed]" in line
        )
    )


class RuntimeCapture(Node):
    """Collect state and sensor messages for one mode."""

    def __init__(self) -> None:
        super().__init__(
            "base_mode_runtime_capture"
        )

        self.joint_names: list[str] = []
        self.joint_values_finite = False
        self.joint_message_count = 0

        self.imu_values_finite = False
        self.imu_message_count = 0

        self.left_wrench_finite = False
        self.left_wrench_count = 0

        self.right_wrench_finite = False
        self.right_wrench_count = 0

        self.odom_values_finite = False
        self.odom_message_count = 0

        self.first_position: (
            list[float] | None
        ) = None

        self.first_orientation: (
            list[float] | None
        ) = None

        self.maximum_translation_m = 0.0
        self.maximum_rotation_rad = 0.0

        self.create_subscription(
            JointState,
            "/joint_states",
            self.joint_callback,
            100,
        )

        self.create_subscription(
            Imu,
            "/pelvis_imu_broadcaster/imu",
            self.imu_callback,
            100,
        )

        self.create_subscription(
            WrenchStamped,
            "/left_foot_ft_broadcaster/wrench",
            self.left_wrench_callback,
            100,
        )

        self.create_subscription(
            WrenchStamped,
            "/right_foot_ft_broadcaster/wrench",
            self.right_wrench_callback,
            100,
        )

        self.create_subscription(
            Odometry,
            "/simulator/floating_base_state",
            self.odom_callback,
            100,
        )

    def joint_callback(
        self,
        message: JointState,
    ) -> None:
        self.joint_message_count += 1
        self.joint_names = list(message.name)

        self.joint_values_finite = finite(
            list(message.position)
            + list(message.velocity)
            + list(message.effort)
        )

    def imu_callback(
        self,
        message: Imu,
    ) -> None:
        self.imu_message_count += 1

        self.imu_values_finite = finite(
            [
                message.orientation.x,
                message.orientation.y,
                message.orientation.z,
                message.orientation.w,
                message.angular_velocity.x,
                message.angular_velocity.y,
                message.angular_velocity.z,
                message.linear_acceleration.x,
                message.linear_acceleration.y,
                message.linear_acceleration.z,
            ]
        )

    @staticmethod
    def wrench_values(
        message: WrenchStamped,
    ) -> list[float]:
        return [
            message.wrench.force.x,
            message.wrench.force.y,
            message.wrench.force.z,
            message.wrench.torque.x,
            message.wrench.torque.y,
            message.wrench.torque.z,
        ]

    def left_wrench_callback(
        self,
        message: WrenchStamped,
    ) -> None:
        self.left_wrench_count += 1
        self.left_wrench_finite = finite(
            self.wrench_values(message)
        )

    def right_wrench_callback(
        self,
        message: WrenchStamped,
    ) -> None:
        self.right_wrench_count += 1
        self.right_wrench_finite = finite(
            self.wrench_values(message)
        )

    def odom_callback(
        self,
        message: Odometry,
    ) -> None:
        self.odom_message_count += 1

        position = [
            message.pose.pose.position.x,
            message.pose.pose.position.y,
            message.pose.pose.position.z,
        ]

        orientation = [
            message.pose.pose.orientation.x,
            message.pose.pose.orientation.y,
            message.pose.pose.orientation.z,
            message.pose.pose.orientation.w,
        ]

        velocity = [
            message.twist.twist.linear.x,
            message.twist.twist.linear.y,
            message.twist.twist.linear.z,
            message.twist.twist.angular.x,
            message.twist.twist.angular.y,
            message.twist.twist.angular.z,
        ]

        self.odom_values_finite = finite(
            position
            + orientation
            + velocity
        )

        if self.first_position is None:
            self.first_position = position
            self.first_orientation = orientation
            return

        translation = math.sqrt(
            sum(
                (
                    current
                    - initial
                ) ** 2
                for current, initial
                in zip(
                    position,
                    self.first_position,
                )
            )
        )

        rotation = quaternion_angle(
            self.first_orientation,
            orientation,
        )

        self.maximum_translation_m = max(
            self.maximum_translation_m,
            translation,
        )

        self.maximum_rotation_rad = max(
            self.maximum_rotation_rad,
            rotation,
        )


if len(sys.argv) != 2:
    print(
        "FAIL: Specify exactly one mode: floating or fixed"
    )

else:
    mode = sys.argv[1].lower()

    if mode not in VALID_MODES:
        print(
            "FAIL: Mode must be floating or fixed."
        )

    else:
        rclpy.init()

        node = RuntimeCapture()

        deadline = (
            time.monotonic()
            + 5.0
        )

        while time.monotonic() < deadline:
            rclpy.spin_once(
                node,
                timeout_sec=0.02,
            )

        topic_output = run_command(
            [
                "ros2",
                "topic",
                "list",
            ]
        )

        available_topics = set(
            topic_output.splitlines()
        )

        observed_controller_states = (
            controller_states()
        )

        effort_count = (
            unclaimed_effort_count()
        )

        checks = {
            "required_topics_present": (
                REQUIRED_TOPICS
                <= available_topics
            ),
            "joint_messages_received": (
                node.joint_message_count > 0
            ),
            "joint_count_23": (
                len(node.joint_names) == 23
            ),
            "joint_values_finite": (
                node.joint_values_finite
            ),
            "imu_messages_received": (
                node.imu_message_count > 0
            ),
            "imu_values_finite": (
                node.imu_values_finite
            ),
            "left_wrench_received": (
                node.left_wrench_count > 0
            ),
            "left_wrench_finite": (
                node.left_wrench_finite
            ),
            "right_wrench_received": (
                node.right_wrench_count > 0
            ),
            "right_wrench_finite": (
                node.right_wrench_finite
            ),
            "odometry_received": (
                node.odom_message_count > 0
            ),
            "odometry_finite": (
                node.odom_values_finite
            ),
            "controller_states_expected": (
                observed_controller_states
                == EXPECTED_CONTROLLER_STATES
            ),
            "unclaimed_effort_interfaces_23": (
                effort_count == 23
            ),
        }

        if mode == "fixed":
            checks[
                "fixed_translation_drift_bounded"
            ] = (
                node.maximum_translation_m
                <= 0.01
            )

            checks[
                "fixed_rotation_drift_bounded"
            ] = (
                node.maximum_rotation_rad
                <= 0.02
            )

        passed = all(
            checks.values()
        )

        report_path = Path(
            "/home/member1/robot_project/humanoid_robot/"
            "ros2_ws/logs/component_00_06/base_mode_regression/"
            f"{mode}_runtime_signature.json"
        )

        report = {
            "section": "00-06.19",
            "mode": mode,
            "status": (
                "passed"
                if passed
                else "failed"
            ),
            "checks": checks,
            "joint_names": sorted(
                node.joint_names
            ),
            "controller_states": (
                observed_controller_states
            ),
            "unclaimed_effort_count": (
                effort_count
            ),
            "required_topics": sorted(
                REQUIRED_TOPICS
            ),
            "missing_topics": sorted(
                REQUIRED_TOPICS
                - available_topics
            ),
            "message_counts": {
                "joint_states": (
                    node.joint_message_count
                ),
                "imu": (
                    node.imu_message_count
                ),
                "left_wrench": (
                    node.left_wrench_count
                ),
                "right_wrench": (
                    node.right_wrench_count
                ),
                "odometry": (
                    node.odom_message_count
                ),
            },
            "maximum_base_translation_m": (
                node.maximum_translation_m
            ),
            "maximum_base_rotation_rad": (
                node.maximum_rotation_rad
            ),
        }

        report_path.write_text(
            json.dumps(
                report,
                indent=2,
            ),
            encoding="utf-8",
        )

        print()
        print("=" * 78)
        print(
            f"SECTION 00-06.19 {mode.upper()} RUNTIME SIGNATURE"
        )
        print("=" * 78)

        for name, result in checks.items():
            print(
                f"{name:42s}: "
                f"{'PASS' if result else 'FAIL'}"
            )

        print()
        print(
            "Maximum base translation:",
            node.maximum_translation_m,
            "m",
        )

        print(
            "Maximum base rotation:",
            node.maximum_rotation_rad,
            "rad",
        )

        print("Report:", report_path)

        if passed:
            print()
            print(
                f"RESULT: {mode} runtime signature PASSED."
            )
        else:
            print()
            print(
                f"RESULT: {mode} runtime signature FAILED."
            )

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()
