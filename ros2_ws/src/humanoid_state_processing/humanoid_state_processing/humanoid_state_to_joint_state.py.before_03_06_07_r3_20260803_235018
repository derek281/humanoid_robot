#!/usr/bin/env python3

"""Publish JointState only from a validated synchronized HumanoidState."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import rclpy
from humanoid_control_msgs.msg import HumanoidState
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import JointState


EXPECTED_JOINT_COUNT = 25
NANOSECONDS_PER_SECOND = 1_000_000_000


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def time_to_nanoseconds(message_time: Any) -> int:
    return (
        int(message_time.sec) * NANOSECONDS_PER_SECOND
        + int(message_time.nanosec)
    )


class HumanoidStateToJointState(Node):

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
        self.declare_parameter("joint_contract_path", "")
        self.declare_parameter(
            "expected_input_frame_id",
            "pelvis_imu_link",
        )

        self.declare_parameter(
            "output_frame_id",
            "pelvis_link",
        )
        self.declare_parameter("max_transport_age_sec", 0.150)
        self.declare_parameter("max_source_joint_age_sec", 0.100)
        self.declare_parameter("max_source_skew_sec", 0.020)
        self.declare_parameter("future_tolerance_sec", 0.050)
        self.declare_parameter(
            "position_limit_tolerance_rad",
            0.005,
        )

        self.input_topic = str(
            self.get_parameter("input_topic").value
        )
        self.output_topic = str(
            self.get_parameter("output_topic").value
        )
        self.expected_input_frame_id = str(
            self.get_parameter(
                "expected_input_frame_id"
            ).value
        )

        self.output_frame_id = str(
            self.get_parameter(
                "output_frame_id"
            ).value
        )

        contract_text = str(
            self.get_parameter("joint_contract_path").value
        )

        if not contract_text:
            raise RuntimeError(
                "joint_contract_path must not be empty"
            )

        contract_path = Path(contract_text).expanduser().resolve()

        if not contract_path.is_file():
            raise RuntimeError(
                f"Joint contract does not exist: {contract_path}"
            )

        self.max_transport_age_sec = float(
            self.get_parameter("max_transport_age_sec").value
        )
        self.max_source_joint_age_sec = float(
            self.get_parameter(
                "max_source_joint_age_sec"
            ).value
        )
        self.max_source_skew_sec = float(
            self.get_parameter("max_source_skew_sec").value
        )
        self.future_tolerance_sec = float(
            self.get_parameter("future_tolerance_sec").value
        )
        self.position_limit_tolerance_rad = float(
            self.get_parameter(
                "position_limit_tolerance_rad"
            ).value
        )

        contract = load_json(contract_path)

        if contract.get("valid") is not True:
            raise RuntimeError("Joint contract is invalid")

        joints = sorted(
            contract["joints"],
            key=lambda record: int(record["sequence_index"]),
        )

        if len(joints) != EXPECTED_JOINT_COUNT:
            raise RuntimeError(
                f"Expected 25 joints, found {len(joints)}"
            )

        self.joint_names = tuple(
            record["joint_name"] for record in joints
        )

        if len(set(self.joint_names)) != EXPECTED_JOINT_COUNT:
            raise RuntimeError(
                "Canonical joint names contain duplicates"
            )

        self.position_limits: dict[
            str,
            tuple[float | None, float | None],
        ] = {}

        for record in joints:
            limit = record["position_limit"]

            if limit["limited"]:
                self.position_limits[record["joint_name"]] = (
                    float(limit["lower_rad"]),
                    float(limit["upper_rad"]),
                )
            else:
                self.position_limits[record["joint_name"]] = (
                    None,
                    None,
                )

        self.publisher = self.create_publisher(
            JointState,
            self.output_topic,
            10,
        )

        self.subscription = self.create_subscription(
            HumanoidState,
            self.input_topic,
            self.on_state,
            10,
        )

        self.last_rejection = ""
        self.order_remap_notice_logged = False

        self.get_logger().info(
            "Started validated HumanoidState-to-JointState adapter: "
            f"input={self.input_topic}, "
            f"output={self.output_topic}, "
            f"input_frame={self.expected_input_frame_id}, "
            f"output_frame={self.output_frame_id}, "
            f"joints={len(self.joint_names)}"
        )

    def reject(self, reason: str) -> None:
        if reason != self.last_rejection:
            self.get_logger().warning(
                f"Rejected HumanoidState: {reason}"
            )
            self.last_rejection = reason

    def validate(self, message: HumanoidState) -> str | None:
        if not message.joint_state_valid:
            return "joint_state_valid is false"

        if not message.imu_valid:
            return "imu_valid is false"

        if not message.synchronized:
            return "synchronized is false"

        if (
            message.header.frame_id
            != self.expected_input_frame_id
        ):
            return (
                "unexpected HumanoidState frame_id: "
                f"detected={message.header.frame_id!r} "
                f"expected={self.expected_input_frame_id!r}"
            )

        incoming_names = tuple(message.joint_names)

        if len(incoming_names) != EXPECTED_JOINT_COUNT:
            return "joint name count is not 25"

        if len(set(incoming_names)) != EXPECTED_JOINT_COUNT:
            return "joint names contain duplicates"

        if set(incoming_names) != set(self.joint_names):
            return "joint name set does not match contract"

        if len(message.position) != EXPECTED_JOINT_COUNT:
            return "position length is not 25"

        if len(message.velocity) != EXPECTED_JOINT_COUNT:
            return "velocity length is not 25"

        if not all(math.isfinite(x) for x in message.position):
            return "position contains non-finite data"

        if not all(math.isfinite(x) for x in message.velocity):
            return "velocity contains non-finite data"

        index_by_name = {
            name: index
            for index, name in enumerate(incoming_names)
        }

        canonical_positions = tuple(
            message.position[index_by_name[name]]
            for name in self.joint_names
        )

        for name, position in zip(
            self.joint_names,
            canonical_positions,
        ):
            lower, upper = self.position_limits[name]

            if lower is None or upper is None:
                continue

            tolerance = self.position_limit_tolerance_rad

            if position < lower - tolerance:
                return f"{name} is below its lower limit"

            if position > upper + tolerance:
                return f"{name} is above its upper limit"

        joint_stamp_ns = time_to_nanoseconds(
            message.joint_stamp
        )

        if joint_stamp_ns <= 0:
            return "joint_stamp is invalid"

        now_ns = self.get_clock().now().nanoseconds
        transport_age = (
            now_ns - joint_stamp_ns
        ) / NANOSECONDS_PER_SECOND

        if transport_age < -self.future_tolerance_sec:
            return "joint_stamp is too far in the future"

        if transport_age > self.max_transport_age_sec:
            return "joint sample is stale"

        if (
            not math.isfinite(message.joint_age_sec)
            or message.joint_age_sec < 0.0
            or message.joint_age_sec
            > self.max_source_joint_age_sec
        ):
            return "joint_age_sec is invalid or stale"

        if (
            not math.isfinite(message.source_skew_sec)
            or message.source_skew_sec < 0.0
            or message.source_skew_sec
            > self.max_source_skew_sec
        ):
            return "source_skew_sec exceeds limit"

        if message.effort_valid:
            if len(message.effort) != EXPECTED_JOINT_COUNT:
                return "valid effort does not contain 25 values"

            if not all(
                math.isfinite(x) for x in message.effort
            ):
                return "valid effort contains non-finite data"

        return None

    def on_state(self, message: HumanoidState) -> None:
        reason = self.validate(message)

        if reason is not None:
            self.reject(reason)
            return

        incoming_names = tuple(message.joint_names)

        index_by_name = {
            name: index
            for index, name in enumerate(incoming_names)
        }

        if (
            incoming_names != self.joint_names
            and not self.order_remap_notice_logged
        ):
            self.get_logger().info(
                "Remapping the live 25-joint HumanoidState "
                "order into the description-contract order"
            )
            self.order_remap_notice_logged = True

        output = JointState()
        output.header.stamp = message.joint_stamp
        output.header.frame_id = self.output_frame_id
        output.name = list(self.joint_names)

        output.position = [
            message.position[index_by_name[name]]
            for name in self.joint_names
        ]

        output.velocity = [
            message.velocity[index_by_name[name]]
            for name in self.joint_names
        ]

        if message.effort_valid:
            output.effort = [
                message.effort[index_by_name[name]]
                for name in self.joint_names
            ]
        else:
            output.effort = []

        self.publisher.publish(output)
        self.last_rejection = ""


def main(args: list[str] | None = None) -> None:
    rclpy.init(args=args)
    node = HumanoidStateToJointState()

    try:
        rclpy.spin(node)
    except (
        KeyboardInterrupt,
        ExternalShutdownException,
    ):
        pass
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
