#!/usr/bin/env python3

"""Validate the live ASIMOV MuJoCo state and sensor topics.

This is a read-only runtime auditor.

Subscriptions
-------------
/clock
    Confirms that simulation time is being published.

/joint_states
    Confirms 23 controlled joints and finite state arrays.

/pelvis_imu_broadcaster/imu
    Confirms finite IMU values and a normalized quaternion.

/left_foot_ft_broadcaster/wrench
/right_foot_ft_broadcaster/wrench
    Confirms finite six-axis wrench values.

/simulator/floating_base_state
    Confirms finite ground-truth pose and velocity.

/left_foot/contact
/right_foot/contact
    Confirms Boolean contact publications.

/foot_contact_state
    Confirms a two-element array containing only 0 or 1.

Safety
------
The node creates no command publisher and cannot write actuator effort.
"""

from __future__ import annotations

import math
import time

import rclpy
from geometry_msgs.msg import WrenchStamped
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import Imu
from sensor_msgs.msg import JointState
from std_msgs.msg import Bool
from std_msgs.msg import Int8MultiArray


def all_finite(values: list[float]) -> bool:
    """Return True when every supplied numeric value is finite."""

    return all(
        math.isfinite(float(value))
        for value in values
    )


class StateSensorRuntimeValidator(Node):
    """Collect and validate one sample from every required topic."""

    def __init__(self) -> None:
        """Create subscriptions and initialize validation storage."""

        super().__init__(
            "state_sensor_runtime_validator"
        )

        # Each key becomes True after a valid message is received.
        self.checks = {
            "clock_received": False,
            "joint_state_received": False,
            "joint_count_23": False,
            "joint_arrays_finite": False,
            "imu_received": False,
            "imu_values_finite": False,
            "imu_quaternion_normalized": False,
            "left_wrench_received": False,
            "left_wrench_finite": False,
            "right_wrench_received": False,
            "right_wrench_finite": False,
            "floating_base_received": False,
            "floating_base_finite": False,
            "left_contact_received": False,
            "right_contact_received": False,
            "combined_contact_received": False,
            "combined_contact_valid": False,
        }

        # Store diagnostic information for the final report.
        self.details: dict[str, object] = {}

        self.create_subscription(
            Clock,
            "/clock",
            self.clock_callback,
            10,
        )

        self.create_subscription(
            JointState,
            "/joint_states",
            self.joint_state_callback,
            10,
        )

        self.create_subscription(
            Imu,
            "/pelvis_imu_broadcaster/imu",
            self.imu_callback,
            10,
        )

        self.create_subscription(
            WrenchStamped,
            "/left_foot_ft_broadcaster/wrench",
            self.left_wrench_callback,
            10,
        )

        self.create_subscription(
            WrenchStamped,
            "/right_foot_ft_broadcaster/wrench",
            self.right_wrench_callback,
            10,
        )

        self.create_subscription(
            Odometry,
            "/simulator/floating_base_state",
            self.floating_base_callback,
            10,
        )

        self.create_subscription(
            Bool,
            "/left_foot/contact",
            self.left_contact_callback,
            10,
        )

        self.create_subscription(
            Bool,
            "/right_foot/contact",
            self.right_contact_callback,
            10,
        )

        self.create_subscription(
            Int8MultiArray,
            "/foot_contact_state",
            self.combined_contact_callback,
            10,
        )

    def clock_callback(
        self,
        message: Clock,
    ) -> None:
        """Record receipt of a valid simulation timestamp."""

        total_nanoseconds = (
            int(message.clock.sec) * 1_000_000_000
            + int(message.clock.nanosec)
        )

        self.checks["clock_received"] = (
            total_nanoseconds >= 0
        )

        self.details["clock_nanoseconds"] = (
            total_nanoseconds
        )

    def joint_state_callback(
        self,
        message: JointState,
    ) -> None:
        """Validate controlled-joint names and numeric arrays."""

        self.checks["joint_state_received"] = True

        joint_count = len(message.name)

        self.details["joint_count"] = joint_count
        self.details["joint_names"] = list(
            message.name
        )

        self.checks["joint_count_23"] = (
            joint_count == 23
            and len(message.position) == 23
            and len(message.velocity) == 23
            and len(message.effort) == 23
        )

        numeric_values = (
            list(message.position)
            + list(message.velocity)
            + list(message.effort)
        )

        self.checks["joint_arrays_finite"] = (
            all_finite(numeric_values)
        )

    def imu_callback(
        self,
        message: Imu,
    ) -> None:
        """Validate all IMU vectors and quaternion normalization."""

        self.checks["imu_received"] = True

        quaternion = [
            message.orientation.x,
            message.orientation.y,
            message.orientation.z,
            message.orientation.w,
        ]

        angular_velocity = [
            message.angular_velocity.x,
            message.angular_velocity.y,
            message.angular_velocity.z,
        ]

        linear_acceleration = [
            message.linear_acceleration.x,
            message.linear_acceleration.y,
            message.linear_acceleration.z,
        ]

        self.checks["imu_values_finite"] = (
            all_finite(
                quaternion
                + angular_velocity
                + linear_acceleration
            )
        )

        quaternion_norm = math.sqrt(
            sum(
                component * component
                for component in quaternion
            )
        )

        self.details["imu_frame_id"] = (
            message.header.frame_id
        )

        self.details["imu_quaternion_norm"] = (
            quaternion_norm
        )

        # Allow a small numerical tolerance around unit length.
        self.checks[
            "imu_quaternion_normalized"
        ] = abs(quaternion_norm - 1.0) <= 0.05

    @staticmethod
    def wrench_values(
        message: WrenchStamped,
    ) -> list[float]:
        """Convert one WrenchStamped message into six scalar values."""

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
        """Validate the left-foot wrench."""

        self.checks["left_wrench_received"] = True

        values = self.wrench_values(message)

        self.checks["left_wrench_finite"] = (
            all_finite(values)
        )

        self.details["left_wrench"] = values
        self.details["left_wrench_frame"] = (
            message.header.frame_id
        )

    def right_wrench_callback(
        self,
        message: WrenchStamped,
    ) -> None:
        """Validate the right-foot wrench."""

        self.checks["right_wrench_received"] = True

        values = self.wrench_values(message)

        self.checks["right_wrench_finite"] = (
            all_finite(values)
        )

        self.details["right_wrench"] = values
        self.details["right_wrench_frame"] = (
            message.header.frame_id
        )

    def floating_base_callback(
        self,
        message: Odometry,
    ) -> None:
        """Validate floating-base pose and velocity values."""

        self.checks[
            "floating_base_received"
        ] = True

        values = [
            message.pose.pose.position.x,
            message.pose.pose.position.y,
            message.pose.pose.position.z,
            message.pose.pose.orientation.x,
            message.pose.pose.orientation.y,
            message.pose.pose.orientation.z,
            message.pose.pose.orientation.w,
            message.twist.twist.linear.x,
            message.twist.twist.linear.y,
            message.twist.twist.linear.z,
            message.twist.twist.angular.x,
            message.twist.twist.angular.y,
            message.twist.twist.angular.z,
        ]

        self.checks["floating_base_finite"] = (
            all_finite(values)
        )

        self.details["odom_frame_id"] = (
            message.header.frame_id
        )

        self.details["odom_child_frame_id"] = (
            message.child_frame_id
        )

    def left_contact_callback(
        self,
        message: Bool,
    ) -> None:
        """Record the left Boolean contact value."""

        self.checks[
            "left_contact_received"
        ] = True

        self.details["left_contact"] = bool(
            message.data
        )

    def right_contact_callback(
        self,
        message: Bool,
    ) -> None:
        """Record the right Boolean contact value."""

        self.checks[
            "right_contact_received"
        ] = True

        self.details["right_contact"] = bool(
            message.data
        )

    def combined_contact_callback(
        self,
        message: Int8MultiArray,
    ) -> None:
        """Validate the temporary two-element contact-state array."""

        self.checks[
            "combined_contact_received"
        ] = True

        contact_values = [
            int(value)
            for value in message.data
        ]

        self.details[
            "combined_contact_state"
        ] = contact_values

        self.checks[
            "combined_contact_valid"
        ] = (
            len(contact_values) == 2
            and all(
                value in (0, 1)
                for value in contact_values
            )
        )

    def all_messages_received(self) -> bool:
        """Return True when all required message-receipt checks passed."""

        receipt_checks = [
            "clock_received",
            "joint_state_received",
            "imu_received",
            "left_wrench_received",
            "right_wrench_received",
            "floating_base_received",
            "left_contact_received",
            "right_contact_received",
            "combined_contact_received",
        ]

        return all(
            self.checks[name]
            for name in receipt_checks
        )


# Initialize the ROS client library.
rclpy.init()

validator = StateSensorRuntimeValidator()

# Use wall-clock time for the auditor's own deadline.
#
# ROS simulation time could be paused, so a wall-clock deadline prevents
# the auditor from waiting forever.
deadline = time.monotonic() + 15.0

while (
    time.monotonic() < deadline
    and not validator.all_messages_received()
):
    rclpy.spin_once(
        validator,
        timeout_sec=0.1,
    )

print()
print("===== SECTION 00-06.16 SENSOR DATA AUDIT =====")

for check_name, passed in validator.checks.items():
    print(
        f"{check_name:36s}: "
        f"{'PASS' if passed else 'FAIL'}"
    )

print()
print("Details:")

for detail_name, value in validator.details.items():
    print(
        f"  {detail_name}: {value}"
    )

print()

if all(validator.checks.values()):
    print(
        "RESULT: Sensor message numerical audit PASSED."
    )
else:
    print(
        "RESULT: Sensor message numerical audit FAILED."
    )

validator.destroy_node()

if rclpy.ok():
    rclpy.shutdown()
