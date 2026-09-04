#!/usr/bin/env python3

"""Isolated single-joint impedance-reference validation publisher."""

from __future__ import annotations

import math

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState

from humanoid_control_msgs.msg import JointImpedanceCommand


class SingleJointImpedanceTestNode(Node):
    """Publish a full command schema with at most one joint enabled."""

    JOINT_NAMES = [
        "left_hip_pitch_joint",
        "left_hip_roll_joint",
        "left_hip_yaw_joint",
        "left_knee_joint",
        "left_ankle_pitch_joint",
        "left_ankle_roll_joint",
        "right_hip_pitch_joint",
        "right_hip_roll_joint",
        "right_hip_yaw_joint",
        "right_knee_joint",
        "right_ankle_pitch_joint",
        "right_ankle_roll_joint",
        "waist_yaw_joint",
        "neck_yaw_joint",
        "neck_pitch_joint",
        "right_shoulder_pitch_joint",
        "right_shoulder_roll_joint",
        "right_shoulder_yaw_joint",
        "right_elbow_joint",
        "left_shoulder_pitch_joint",
        "left_shoulder_roll_joint",
        "left_shoulder_yaw_joint",
        "left_elbow_joint",
    ]

    def __init__(self) -> None:
        super().__init__("single_joint_impedance_test_node")

        self.declare_parameter(
            "command_topic",
            "/humanoid/control/joint_impedance_candidate",
        )
        self.declare_parameter("joint_state_topic", "/joint_states")
        self.declare_parameter("publish_rate_hz", 20.0)
        self.declare_parameter("joint_state_timeout_sec", 0.15)
        self.declare_parameter("target_joint", "left_elbow_joint")
        self.declare_parameter("armed", False)
        self.declare_parameter("target_offset_rad", 0.0)
        self.declare_parameter("maximum_absolute_offset_rad", 0.20)
        self.declare_parameter("maximum_ramp_rate_rad_per_sec", 0.05)
        self.declare_parameter("kp", 20.0)
        self.declare_parameter("kd", 2.0)

        self._target_joint = str(
            self.get_parameter("target_joint").value
        )
        if self._target_joint not in self.JOINT_NAMES:
            raise RuntimeError(
                "target_joint is not in the canonical 23-joint command "
                f"list: {self._target_joint}"
            )

        self._target_index = self.JOINT_NAMES.index(self._target_joint)
        publish_rate_hz = float(
            self.get_parameter("publish_rate_hz").value
        )
        self._state_timeout_sec = float(
            self.get_parameter("joint_state_timeout_sec").value
        )
        self._maximum_offset = float(
            self.get_parameter("maximum_absolute_offset_rad").value
        )
        self._maximum_ramp_rate = float(
            self.get_parameter("maximum_ramp_rate_rad_per_sec").value
        )
        self._kp = float(self.get_parameter("kp").value)
        self._kd = float(self.get_parameter("kd").value)

        if publish_rate_hz <= 0.0:
            raise RuntimeError("publish_rate_hz must be positive")
        if self._state_timeout_sec <= 0.0:
            raise RuntimeError("joint_state_timeout_sec must be positive")
        if self._maximum_offset <= 0.0:
            raise RuntimeError(
                "maximum_absolute_offset_rad must be positive"
            )
        if self._maximum_ramp_rate <= 0.0:
            raise RuntimeError(
                "maximum_ramp_rate_rad_per_sec must be positive"
            )
        if self._kp < 0.0 or self._kd < 0.0:
            raise RuntimeError("kp and kd must be nonnegative")

        command_topic = str(
            self.get_parameter("command_topic").value
        )
        joint_state_topic = str(
            self.get_parameter("joint_state_topic").value
        )

        self._publisher = self.create_publisher(
            JointImpedanceCommand,
            command_topic,
            10,
        )
        self._subscription = self.create_subscription(
            JointState,
            joint_state_topic,
            self._joint_state_callback,
            10,
        )

        self._positions: list[float] | None = None
        self._state_receipt_time = None
        self._baseline_position: float | None = None
        self._commanded_offset = 0.0
        self._previous_armed = False
        self._sequence = 0
        self._last_timer_time = self.get_clock().now()

        self._timer = self.create_timer(
            1.0 / publish_rate_hz,
            self._publish_command,
        )

        self.get_logger().info(
            "Single-joint impedance test publisher ready: "
            f"target={self._target_joint}, armed=false, "
            f"kp={self._kp}, kd={self._kd}, "
            f"maximum_offset={self._maximum_offset} rad."
        )

    def _joint_state_callback(self, message: JointState) -> None:
        if len(message.name) != len(message.position):
            return

        position_by_name = {
            name: float(position)
            for name, position in zip(message.name, message.position)
            if math.isfinite(float(position))
        }
        if not all(name in position_by_name for name in self.JOINT_NAMES):
            return

        self._positions = [
            position_by_name[name] for name in self.JOINT_NAMES
        ]
        self._state_receipt_time = self.get_clock().now()

        if self._baseline_position is None:
            self._baseline_position = self._positions[self._target_index]

    def _publish_command(self) -> None:
        now = self.get_clock().now()
        elapsed = max(
            0.0,
            min(
                0.25,
                (now - self._last_timer_time).nanoseconds / 1.0e9,
            ),
        )
        self._last_timer_time = now

        if self._positions is None or self._state_receipt_time is None:
            return

        state_age_sec = (
            now - self._state_receipt_time
        ).nanoseconds / 1.0e9
        armed = bool(self.get_parameter("armed").value)
        state_fresh = 0.0 <= state_age_sec <= self._state_timeout_sec

        if not state_fresh:
            armed = False
            self._previous_armed = False

        current_target_position = self._positions[self._target_index]
        if not armed:
            self._baseline_position = current_target_position
            self._commanded_offset = 0.0
        elif not self._previous_armed:
            self._baseline_position = current_target_position
            self._commanded_offset = 0.0
            self.get_logger().info(
                "Single-joint test armed: "
                f"baseline={self._baseline_position:.6f} rad."
            )

        requested_offset = float(
            self.get_parameter("target_offset_rad").value
        )
        if not math.isfinite(requested_offset):
            requested_offset = 0.0
            armed = False

        requested_offset = max(
            -self._maximum_offset,
            min(self._maximum_offset, requested_offset),
        )

        if armed:
            maximum_step = self._maximum_ramp_rate * elapsed
            difference = requested_offset - self._commanded_offset
            self._commanded_offset += max(
                -maximum_step,
                min(maximum_step, difference),
            )

        desired_position = list(self._positions)
        if self._baseline_position is not None:
            desired_position[self._target_index] = (
                self._baseline_position + self._commanded_offset
            )

        kp = [0.0] * len(self.JOINT_NAMES)
        kd = [0.0] * len(self.JOINT_NAMES)
        enabled = [False] * len(self.JOINT_NAMES)

        if armed and state_fresh:
            kp[self._target_index] = self._kp
            kd[self._target_index] = self._kd
            enabled[self._target_index] = True

        message = JointImpedanceCommand()
        message.header.stamp = now.to_msg()
        self._sequence += 1
        message.sequence = self._sequence
        message.joint_names = list(self.JOINT_NAMES)
        message.desired_position = desired_position
        message.desired_velocity = [0.0] * len(self.JOINT_NAMES)
        message.feedforward_torque = [0.0] * len(self.JOINT_NAMES)
        message.kp = kp
        message.kd = kd
        message.enabled = enabled

        self._publisher.publish(message)
        self._previous_armed = armed


def main(args=None) -> None:
    rclpy.init(args=args)
    node = SingleJointImpedanceTestNode()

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
