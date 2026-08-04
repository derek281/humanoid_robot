#!/usr/bin/env python3
"""Layer 03-02 strict HumanoidState-to-JointState adapter.

The adapter is the only path from the canonical synchronized state into
``robot_state_publisher``. It rejects invalid, incomplete, nonfinite, or
noncanonical samples instead of allowing raw backend state to bypass Layer
03-01 validation.
"""

from __future__ import annotations

import math

import rclpy
from diagnostic_msgs.msg import DiagnosticStatus
from humanoid_control_msgs.msg import HumanoidState
from rclpy.node import Node
from sensor_msgs.msg import JointState

from .common import (
    CANONICAL_JOINT_NAMES,
    diagnostic_array,
    finite,
    message_joint_map,
    best_effort_qos,
    reliable_qos,
    spin_node,
)


class HumanoidStateToJointState(Node):
    """Publish validated canonical JointState for articulated TF."""

    def __init__(self) -> None:
        super().__init__("humanoid_state_to_joint_state")

        self.declare_parameter(
            "input_topic",
            "/humanoid/state/synchronized",
        )
        self.declare_parameter(
            "output_topic",
            "/humanoid/state/joint_states_validated",
        )
        self.declare_parameter("diagnostics_topic", "/diagnostics")

        self._published = 0
        self._rejected = 0
        self._last_reason = "WAITING_FOR_INPUT"

        self._publisher = self.create_publisher(
            JointState,
            str(self.get_parameter("output_topic").value),
            best_effort_qos(10),
        )
        self._diagnostics_publisher = self.create_publisher(
            __import__(
                "diagnostic_msgs.msg",
                fromlist=["DiagnosticArray"],
            ).DiagnosticArray,
            str(self.get_parameter("diagnostics_topic").value),
            reliable_qos(10),
        )

        self.create_subscription(
            HumanoidState,
            str(self.get_parameter("input_topic").value),
            self._on_state,
            reliable_qos(10),
        )
        self.create_timer(1.0, self._publish_diagnostics)

        self.get_logger().info(
            "LAYER03 REPAIR JOINTSTATE ADAPTER STARTED"
        )

    def _on_state(self, message: HumanoidState) -> None:
        """Validate and republish one canonical joint sample."""

        try:
            if hasattr(message, "joint_state_valid"):
                if not bool(message.joint_state_valid):
                    raise ValueError("joint_state_valid is false")

            if hasattr(message, "synchronized"):
                if not bool(message.synchronized):
                    raise ValueError("synchronized is false")

            mapping = message_joint_map(message)

            if len(message.position) != 25:
                raise ValueError("position must contain 25 values")

            if len(message.velocity) != 25:
                raise ValueError("velocity must contain 25 values")

            if not finite(message.position):
                raise ValueError("position contains nonfinite values")

            if not finite(message.velocity):
                raise ValueError("velocity contains nonfinite values")

            output = JointState()
            output.header.stamp = (
                message.joint_stamp
                if hasattr(message, "joint_stamp")
                else message.header.stamp
            )
            output.name = list(CANONICAL_JOINT_NAMES)
            output.position = [
                float(message.position[mapping[name]])
                for name in CANONICAL_JOINT_NAMES
            ]
            output.velocity = [
                float(message.velocity[mapping[name]])
                for name in CANONICAL_JOINT_NAMES
            ]

            effort_valid = (
                bool(getattr(message, "effort_valid", False))
                and len(message.effort) == 25
                and finite(message.effort)
            )

            if effort_valid:
                output.effort = [
                    float(message.effort[mapping[name]])
                    for name in CANONICAL_JOINT_NAMES
                ]

        except (ValueError, IndexError) as error:
            self._rejected += 1
            self._last_reason = f"REJECTED: {error}"
            return

        self._publisher.publish(output)
        self._published += 1
        self._last_reason = "HEALTHY"

    def _publish_diagnostics(self) -> None:
        """Publish adapter health."""

        level = (
            DiagnosticStatus.OK
            if self._last_reason == "HEALTHY"
            else DiagnosticStatus.WARN
        )

        self._diagnostics_publisher.publish(
            diagnostic_array(
                stamp=self.get_clock().now().to_msg(),
                name="layer03/state_to_joint_state",
                level=level,
                message=self._last_reason,
                values={
                    "published": self._published,
                    "rejected": self._rejected,
                },
            )
        )


def main(args=None) -> None:
    """Run the strict Layer 03-02 adapter."""

    rclpy.init(args=args)
    spin_node(HumanoidStateToJointState())


if __name__ == "__main__":
    main()
