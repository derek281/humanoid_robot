#!/usr/bin/env python3

"""Convert synchronized HumanoidState into canonical validated JointState."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import rclpy
from ament_index_python.packages import get_package_share_directory
from humanoid_control_msgs.msg import HumanoidState
from rclpy.node import Node
from rclpy.executors import ExternalShutdownException
from sensor_msgs.msg import JointState


EXPECTED_JOINT_COUNT = 25
NANOSECONDS_PER_SECOND = 1_000_000_000


def stamp_to_nanoseconds(stamp: Any) -> int:
    """Convert a ROS Time-like message to integer nanoseconds."""

    return (
        int(stamp.sec) * NANOSECONDS_PER_SECOND
        + int(stamp.nanosec)
    )


class HumanoidStateToJointState(Node):
    """Validate and canonically reorder synchronized humanoid joint state."""

    def __init__(self) -> None:
        super().__init__("humanoid_state_to_joint_state")

        default_contract = str(
            Path(get_package_share_directory("humanoid_description"))
            / "config"
            / "asimov_urdf_joint_frame_contract.json"
        )

        self.declare_parameter(
            "input_topic",
            "/humanoid/state/synchronized",
        )
        self.declare_parameter(
            "output_topic",
            "/humanoid/state/joint_states_validated",
        )
        self.declare_parameter(
            "joint_contract_path",
            default_contract,
        )
        self.declare_parameter("expected_frame_id", "pelvis_link")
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
        self.expected_frame_id = str(
            self.get_parameter("expected_frame_id").value
        )
        self.max_transport_age_sec = float(
            self.get_parameter("max_transport_age_sec").value
        )
        self.max_source_joint_age_sec = float(
            self.get_parameter("max_source_joint_age_sec").value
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

        contract_path = Path(
            str(self.get_parameter("joint_contract_path").value)
        ).expanduser().resolve()

        contract = self._load_contract(contract_path)
        ordered_records = sorted(
            contract["joints"],
            key=lambda record: int(record["sequence_index"]),
        )

        if len(ordered_records) != EXPECTED_JOINT_COUNT:
            raise RuntimeError(
                "The canonical contract must contain exactly 25 joints"
            )

        self.joint_names = tuple(
            str(record["joint_name"])
            for record in ordered_records
        )

        if len(set(self.joint_names)) != EXPECTED_JOINT_COUNT:
            raise RuntimeError(
                "The canonical joint contract contains duplicate names"
            )

        self.position_limits: dict[
            str,
            tuple[bool, float, float],
        ] = {}

        for record in ordered_records:
            name = str(record["joint_name"])
            limit = record["position_limit"]
            self.position_limits[name] = (
                bool(limit["limited"]),
                float(limit.get("lower_rad", 0.0)),
                float(limit.get("upper_rad", 0.0)),
            )

        self.publisher = self.create_publisher(
            JointState,
            self.output_topic,
            10,
        )
        self.subscription = self.create_subscription(
            HumanoidState,
            self.input_topic,
            self._on_state,
            10,
        )

        self.last_rejection = ""
        self.order_remap_notice_logged = False

        self.get_logger().info(
            "Started validated HumanoidState-to-JointState adapter: "
            f"input={self.input_topic}, "
            f"output={self.output_topic}, "
            f"joints={len(self.joint_names)}"
        )

    @staticmethod
    def _load_contract(path: Path) -> dict[str, Any]:
        if not path.is_file():
            raise RuntimeError(
                f"Joint-frame contract does not exist: {path}"
            )

        contract = json.loads(path.read_text(encoding="utf-8"))

        if contract.get("valid") is not True:
            raise RuntimeError(
                f"Joint-frame contract is not accepted: {path}"
            )

        if not isinstance(contract.get("joints"), list):
            raise RuntimeError(
                f"Joint-frame contract has no joint list: {path}"
            )

        return contract

    def _reject(self, reason: str) -> None:
        """Log a changed rejection reason without flooding rosout."""

        if reason != self.last_rejection:
            self.get_logger().warning(
                f"Rejected HumanoidState: {reason}"
            )
            self.last_rejection = reason

    def _validate(
        self,
        message: HumanoidState,
    ) -> tuple[
        str | None,
        dict[str, int] | None,
    ]:
        if not message.joint_state_valid:
            return "joint_state_valid is false", None

        if not message.imu_valid:
            return "imu_valid is false", None

        if not message.synchronized:
            return "synchronized is false", None

        if message.header.frame_id != self.expected_frame_id:
            return (
                "header frame does not match expected frame "
                f"{self.expected_frame_id!r}",
                None,
            )

        incoming_names = tuple(message.joint_names)

        if len(incoming_names) != EXPECTED_JOINT_COUNT:
            return "joint name count is not 25", None

        if len(set(incoming_names)) != EXPECTED_JOINT_COUNT:
            return "joint names contain duplicates", None

        if set(incoming_names) != set(self.joint_names):
            return "joint name set does not match contract", None

        if len(message.position) != EXPECTED_JOINT_COUNT:
            return "position length is not 25", None

        if len(message.velocity) != EXPECTED_JOINT_COUNT:
            return "velocity length is not 25", None

        if not all(math.isfinite(value) for value in message.position):
            return "position contains non-finite values", None

        if not all(math.isfinite(value) for value in message.velocity):
            return "velocity contains non-finite values", None

        if message.effort_valid:
            if len(message.effort) != EXPECTED_JOINT_COUNT:
                return (
                    "effort_valid is true but effort length is not 25",
                    None,
                )

            if not all(math.isfinite(value) for value in message.effort):
                return (
                    "effort_valid is true but effort contains "
                    "non-finite values",
                    None,
                )

        joint_stamp_ns = stamp_to_nanoseconds(message.joint_stamp)

        if joint_stamp_ns <= 0:
            return "joint_stamp is invalid", None

        now_ns = self.get_clock().now().nanoseconds
        transport_age_sec = (
            now_ns - joint_stamp_ns
        ) / NANOSECONDS_PER_SECOND

        if transport_age_sec > self.max_transport_age_sec:
            return "joint sample is stale", None

        if transport_age_sec < -self.future_tolerance_sec:
            return "joint sample is too far in the future", None

        joint_age_sec = float(message.joint_age_sec)

        if (
            not math.isfinite(joint_age_sec)
            or joint_age_sec < 0.0
            or joint_age_sec > self.max_source_joint_age_sec
        ):
            return "joint_age_sec is invalid or stale", None

        source_skew_sec = float(message.source_skew_sec)

        if (
            not math.isfinite(source_skew_sec)
            or source_skew_sec < 0.0
            or source_skew_sec > self.max_source_skew_sec
        ):
            return "source_skew_sec exceeds the accepted limit", None

        index_by_name = {
            name: index
            for index, name in enumerate(incoming_names)
        }

        for name in self.joint_names:
            position = float(
                message.position[index_by_name[name]]
            )
            limited, lower, upper = self.position_limits[name]

            if not limited:
                continue

            if position < (
                lower - self.position_limit_tolerance_rad
            ):
                return (
                    f"{name} below limit: "
                    f"value={position:.9f}, lower={lower:.9f}",
                    None,
                )

            if position > (
                upper + self.position_limit_tolerance_rad
            ):
                return (
                    f"{name} above limit: "
                    f"value={position:.9f}, upper={upper:.9f}",
                    None,
                )

        return None, index_by_name

    def _on_state(self, message: HumanoidState) -> None:
        rejection, index_by_name = self._validate(message)

        if rejection is not None or index_by_name is None:
            self._reject(rejection or "unknown validation failure")
            return

        incoming_names = tuple(message.joint_names)

        if (
            incoming_names != self.joint_names
            and not self.order_remap_notice_logged
        ):
            self.get_logger().info(
                "Remapping the live 25-joint HumanoidState order "
                "into the description-contract order"
            )
            self.order_remap_notice_logged = True

        output = JointState()
        output.header.stamp = message.joint_stamp
        output.header.frame_id = self.expected_frame_id
        output.name = list(self.joint_names)
        output.position = [
            float(message.position[index_by_name[name]])
            for name in self.joint_names
        ]
        output.velocity = [
            float(message.velocity[index_by_name[name]])
            for name in self.joint_names
        ]

        if message.effort_valid:
            output.effort = [
                float(message.effort[index_by_name[name]])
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
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
