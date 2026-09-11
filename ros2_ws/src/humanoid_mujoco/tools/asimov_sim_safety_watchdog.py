#!/usr/bin/env python3

"""Publish ASIMOV MuJoCo safety diagnostics.

This watchdog is read-only.

Subscribed topics
-----------------
/joint_states
/pelvis_imu_broadcaster/imu
/left_foot_ft_broadcaster/wrench
/right_foot_ft_broadcaster/wrench

Published topic
---------------
/diagnostics

Diagnostic levels
-----------------
OK
    All state values are finite and inside normal operating ranges.

WARN
    A joint is near its hard position limit or a topic is becoming stale.

ERROR
    A required joint is missing, a value is nonfinite, a joint exceeds its
    hard limit, or a required topic is stale.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from diagnostic_msgs.msg import DiagnosticStatus
from diagnostic_msgs.msg import KeyValue
from geometry_msgs.msg import WrenchStamped
from rclpy.node import Node
from sensor_msgs.msg import Imu
from sensor_msgs.msg import JointState


MANIFEST_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/"
    "ros2_ws/logs/component_00_06/safety/"
    "asimov_safety_manifest.json"
)


def finite(values: list[float]) -> bool:
    """Return True when all numeric values are finite."""

    return all(
        math.isfinite(float(value))
        for value in values
    )


def key_value(
    key: str,
    value: object,
) -> KeyValue:
    """Create one diagnostic key/value entry."""

    item = KeyValue()
    item.key = key
    item.value = str(value)

    return item


class KUT Humanoid RobotSafetyWatchdog(Node):
    """Monitor joint, IMU and force-torque state."""

    def __init__(self) -> None:
        super().__init__(
            "asimov_sim_safety_watchdog"
        )

        manifest = json.loads(
            MANIFEST_PATH.read_text(
                encoding="utf-8"
            )
        )

        self.joint_limits: dict[
            str,
            tuple[float, float],
        ] = {}

        for actuator in manifest[
            "actuators"
        ]:
            joint_range = actuator.get(
                "joint_range"
            )

            if joint_range is None:
                continue

            self.joint_limits[
                actuator["target_joint_name"]
            ] = (
                float(joint_range[0]),
                float(joint_range[1]),
            )

        self.expected_joint_names = set(
            self.joint_limits
        )

        self.latest_joint_state: (
            JointState | None
        ) = None

        self.latest_imu: Imu | None = None

        self.latest_left_wrench: (
            WrenchStamped | None
        ) = None

        self.latest_right_wrench: (
            WrenchStamped | None
        ) = None

        self.received_wall_time = {
            "joint_states": None,
            "imu": None,
            "left_wrench": None,
            "right_wrench": None,
        }

        self.create_subscription(
            JointState,
            "/joint_states",
            self.joint_callback,
            20,
        )

        self.create_subscription(
            Imu,
            "/pelvis_imu_broadcaster/imu",
            self.imu_callback,
            20,
        )

        self.create_subscription(
            WrenchStamped,
            "/left_foot_ft_broadcaster/wrench",
            self.left_wrench_callback,
            20,
        )

        self.create_subscription(
            WrenchStamped,
            "/right_foot_ft_broadcaster/wrench",
            self.right_wrench_callback,
            20,
        )

        self.diagnostics_publisher = (
            self.create_publisher(
                DiagnosticArray,
                "/diagnostics",
                10,
            )
        )

        # This node intentionally uses wall time rather than MuJoCo time.
        self.create_timer(
            0.1,
            self.publish_diagnostics,
        )

    def joint_callback(
        self,
        message: JointState,
    ) -> None:
        self.latest_joint_state = message
        self.received_wall_time[
            "joint_states"
        ] = time.monotonic()

    def imu_callback(
        self,
        message: Imu,
    ) -> None:
        self.latest_imu = message
        self.received_wall_time[
            "imu"
        ] = time.monotonic()

    def left_wrench_callback(
        self,
        message: WrenchStamped,
    ) -> None:
        self.latest_left_wrench = message
        self.received_wall_time[
            "left_wrench"
        ] = time.monotonic()

    def right_wrench_callback(
        self,
        message: WrenchStamped,
    ) -> None:
        self.latest_right_wrench = message
        self.received_wall_time[
            "right_wrench"
        ] = time.monotonic()

    def topic_age(
        self,
        topic_key: str,
    ) -> float:
        received = self.received_wall_time[
            topic_key
        ]

        if received is None:
            return float("inf")

        return (
            time.monotonic()
            - received
        )

    def joint_status(
        self,
    ) -> DiagnosticStatus:
        status = DiagnosticStatus()
        status.name = (
            "ASIMOV MuJoCo/Joint Safety"
        )
        status.hardware_id = (
            "asimov_mujoco"
        )

        if self.latest_joint_state is None:
            status.level = (
                DiagnosticStatus.ERROR
            )
            status.message = (
                "No joint-state message received"
            )
            return status

        names = list(
            self.latest_joint_state.name
        )

        positions = list(
            self.latest_joint_state.position
        )

        velocities = list(
            self.latest_joint_state.velocity
        )

        efforts = list(
            self.latest_joint_state.effort
        )

        actual_names = set(names)

        missing_names = sorted(
            self.expected_joint_names
            - actual_names
        )

        status.values.append(
            key_value(
                "joint_count",
                len(names),
            )
        )

        status.values.append(
            key_value(
                "topic_age_seconds",
                f"{self.topic_age('joint_states'):.6f}",
            )
        )

        if missing_names:
            status.level = (
                DiagnosticStatus.ERROR
            )
            status.message = (
                "Controlled joints are missing"
            )
            status.values.append(
                key_value(
                    "missing_joints",
                    missing_names,
                )
            )
            return status

        if not finite(
            positions
            + velocities
            + efforts
        ):
            status.level = (
                DiagnosticStatus.ERROR
            )
            status.message = (
                "Nonfinite joint state detected"
            )
            return status

        positions_by_name = dict(
            zip(
                names,
                positions,
            )
        )

        outside_limits: list[str] = []
        near_limits: list[str] = []

        for joint_name, (
            minimum,
            maximum,
        ) in self.joint_limits.items():
            position = positions_by_name[
                joint_name
            ]

            if (
                position < minimum
                or position > maximum
            ):
                outside_limits.append(
                    joint_name
                )
                continue

            span = maximum - minimum
            warning_margin = (
                0.05 * span
            )

            if (
                position
                <= minimum + warning_margin
                or position
                >= maximum - warning_margin
            ):
                near_limits.append(
                    joint_name
                )

        if outside_limits:
            status.level = (
                DiagnosticStatus.ERROR
            )
            status.message = (
                "Joint hard limit exceeded"
            )
            status.values.append(
                key_value(
                    "outside_limits",
                    outside_limits,
                )
            )

        elif self.topic_age(
            "joint_states"
        ) > 1.0:
            status.level = (
                DiagnosticStatus.ERROR
            )
            status.message = (
                "Joint states are stale"
            )

        elif near_limits:
            status.level = (
                DiagnosticStatus.WARN
            )
            status.message = (
                "Joint approaching hard limit"
            )
            status.values.append(
                key_value(
                    "near_limits",
                    near_limits,
                )
            )

        else:
            status.level = (
                DiagnosticStatus.OK
            )
            status.message = (
                "Joint states are safe"
            )

        return status

    def imu_status(
        self,
    ) -> DiagnosticStatus:
        status = DiagnosticStatus()
        status.name = (
            "ASIMOV MuJoCo/Pelvis IMU"
        )
        status.hardware_id = (
            "asimov_mujoco"
        )

        if self.latest_imu is None:
            status.level = (
                DiagnosticStatus.ERROR
            )
            status.message = (
                "No IMU message received"
            )
            return status

        quaternion = [
            self.latest_imu.orientation.x,
            self.latest_imu.orientation.y,
            self.latest_imu.orientation.z,
            self.latest_imu.orientation.w,
        ]

        angular_velocity = [
            self.latest_imu.angular_velocity.x,
            self.latest_imu.angular_velocity.y,
            self.latest_imu.angular_velocity.z,
        ]

        linear_acceleration = [
            self.latest_imu.linear_acceleration.x,
            self.latest_imu.linear_acceleration.y,
            self.latest_imu.linear_acceleration.z,
        ]

        quaternion_norm = math.sqrt(
            sum(
                value * value
                for value in quaternion
            )
        )

        status.values.append(
            key_value(
                "quaternion_norm",
                f"{quaternion_norm:.9f}",
            )
        )

        status.values.append(
            key_value(
                "topic_age_seconds",
                f"{self.topic_age('imu'):.6f}",
            )
        )

        if not finite(
            quaternion
            + angular_velocity
            + linear_acceleration
        ):
            status.level = (
                DiagnosticStatus.ERROR
            )
            status.message = (
                "Nonfinite IMU data detected"
            )

        elif abs(
            quaternion_norm - 1.0
        ) > 0.05:
            status.level = (
                DiagnosticStatus.ERROR
            )
            status.message = (
                "IMU quaternion is invalid"
            )

        elif self.topic_age("imu") > 1.0:
            status.level = (
                DiagnosticStatus.ERROR
            )
            status.message = (
                "IMU data is stale"
            )

        else:
            status.level = (
                DiagnosticStatus.OK
            )
            status.message = (
                "IMU data is valid"
            )

        return status

    def wrench_status(
        self,
        side: str,
        message: WrenchStamped | None,
        age_key: str,
    ) -> DiagnosticStatus:
        status = DiagnosticStatus()
        status.name = (
            f"ASIMOV MuJoCo/{side} Foot Wrench"
        )
        status.hardware_id = (
            "asimov_mujoco"
        )

        if message is None:
            status.level = (
                DiagnosticStatus.ERROR
            )
            status.message = (
                "No wrench message received"
            )
            return status

        values = [
            message.wrench.force.x,
            message.wrench.force.y,
            message.wrench.force.z,
            message.wrench.torque.x,
            message.wrench.torque.y,
            message.wrench.torque.z,
        ]

        status.values.append(
            key_value(
                "topic_age_seconds",
                f"{self.topic_age(age_key):.6f}",
            )
        )

        if not finite(values):
            status.level = (
                DiagnosticStatus.ERROR
            )
            status.message = (
                "Nonfinite wrench detected"
            )

        elif self.topic_age(age_key) > 1.0:
            status.level = (
                DiagnosticStatus.ERROR
            )
            status.message = (
                "Wrench data is stale"
            )

        else:
            status.level = (
                DiagnosticStatus.OK
            )
            status.message = (
                "Wrench data is valid"
            )

        return status

    def publish_diagnostics(self) -> None:
        message = DiagnosticArray()

        message.header.stamp = (
            self.get_clock()
            .now()
            .to_msg()
        )

        message.status = [
            self.joint_status(),
            self.imu_status(),
            self.wrench_status(
                "Left",
                self.latest_left_wrench,
                "left_wrench",
            ),
            self.wrench_status(
                "Right",
                self.latest_right_wrench,
                "right_wrench",
            ),
        ]

        self.diagnostics_publisher.publish(
            message
        )


def main() -> None:
    rclpy.init()

    node = KUT Humanoid RobotSafetyWatchdog()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
