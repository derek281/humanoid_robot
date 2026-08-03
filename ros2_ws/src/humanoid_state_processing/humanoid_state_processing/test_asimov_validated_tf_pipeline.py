#!/usr/bin/env python3

"""End-to-end test of the validated HumanoidState-to-TF pipeline."""

from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path
from typing import Any

import rclpy
from humanoid_control_msgs.msg import HumanoidState
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from sensor_msgs.msg import JointState
from tf2_msgs.msg import TFMessage


EXPECTED_JOINT_COUNT = 25
NANOSECONDS_PER_SECOND = 1_000_000_000


def load_json(path: Path) -> dict[str, Any]:
    """Load one accepted JSON contract."""

    return json.loads(path.read_text(encoding="utf-8"))


def set_stamp(stamp: Any, nanoseconds: int) -> None:
    """Assign a nanosecond timestamp to a ROS Time message."""

    stamp.sec = int(
        nanoseconds // NANOSECONDS_PER_SECOND
    )
    stamp.nanosec = int(
        nanoseconds % NANOSECONDS_PER_SECOND
    )


def stamp_to_nanoseconds(stamp: Any) -> int:
    """Convert a ROS Time message to integer nanoseconds."""

    return (
        int(stamp.sec) * NANOSECONDS_PER_SECOND
        + int(stamp.nanosec)
    )


def neutral_position(
    position_limit: dict[str, Any],
) -> float:
    """Return a bounded neutral position."""

    if not position_limit["limited"]:
        return 0.0

    lower = float(position_limit["lower_rad"])
    upper = float(position_limit["upper_rad"])

    if lower <= 0.0 <= upper:
        return 0.0

    return 0.5 * (lower + upper)


class ValidatedTfPipelineTest(Node):
    """Publish HumanoidState and observe JointState plus TF."""

    def __init__(
        self,
        input_topic: str,
        joint_state_topic: str,
        tf_topic: str,
        joint_names: list[str],
        positions: list[float],
        expected_tf_pairs: set[tuple[str, str]],
    ) -> None:
        super().__init__(
            "asimov_validated_tf_pipeline_test"
        )

        self.joint_names = joint_names
        self.positions = positions
        self.expected_tf_pairs = expected_tf_pairs

        self.sequence = 0
        self.published_joint_stamp_ns = 0

        self.validated_joint_state_count = 0
        self.latest_joint_state: JointState | None = None
        self.observed_tf_pairs: set[
            tuple[str, str]
        ] = set()

        self.state_publisher = self.create_publisher(
            HumanoidState,
            input_topic,
            10,
        )

        self.joint_state_subscription = (
            self.create_subscription(
                JointState,
                joint_state_topic,
                self.on_joint_state,
                10,
            )
        )

        tf_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=100,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.tf_subscription = self.create_subscription(
            TFMessage,
            tf_topic,
            self.on_tf,
            tf_qos,
        )

    def on_joint_state(
        self,
        message: JointState,
    ) -> None:
        """Capture validated adapter output."""

        self.validated_joint_state_count += 1
        self.latest_joint_state = message

    def on_tf(self, message: TFMessage) -> None:
        """Capture every articulated parent-child pair."""

        for transform in message.transforms:
            parent = transform.header.frame_id.lstrip("/")
            child = transform.child_frame_id.lstrip("/")

            self.observed_tf_pairs.add((parent, child))

    def make_valid_state(self) -> HumanoidState:
        """Create one valid synchronized ASIMOV state."""

        message = HumanoidState()

        now_ns = self.get_clock().now().nanoseconds

        # Use the same fresh physical sample time for joints and IMU.
        joint_stamp_ns = now_ns
        imu_stamp_ns = now_ns

        set_stamp(message.header.stamp, now_ns)
        message.header.frame_id = "pelvis_link"

        set_stamp(message.joint_stamp, joint_stamp_ns)
        set_stamp(message.imu_stamp, imu_stamp_ns)

        self.published_joint_stamp_ns = joint_stamp_ns

        self.sequence += 1
        message.sequence = self.sequence

        message.joint_age_sec = 0.0
        message.imu_age_sec = 0.0
        message.source_skew_sec = 0.0

        message.joint_names = list(self.joint_names)
        message.position = list(self.positions)
        message.velocity = [
            0.0
        ] * EXPECTED_JOINT_COUNT

        message.effort = [
            math.nan
        ] * EXPECTED_JOINT_COUNT
        message.effort_valid = False

        message.pelvis_orientation.x = 0.0
        message.pelvis_orientation.y = 0.0
        message.pelvis_orientation.z = 0.0
        message.pelvis_orientation.w = 1.0

        message.pelvis_angular_velocity.x = 0.0
        message.pelvis_angular_velocity.y = 0.0
        message.pelvis_angular_velocity.z = 0.0

        message.pelvis_linear_acceleration.x = 0.0
        message.pelvis_linear_acceleration.y = 0.0
        message.pelvis_linear_acceleration.z = 9.80665

        message.joint_state_valid = True
        message.imu_valid = True
        message.synchronized = True

        return message


def main() -> None:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--contract",
        required=True,
        type=Path,
    )
    parser.add_argument(
        "--input-topic",
        default="/test/humanoid/state/synchronized",
    )
    parser.add_argument(
        "--joint-state-topic",
        default=(
            "/test/humanoid/state/"
            "joint_states_validated"
        ),
    )
    parser.add_argument(
        "--tf-topic",
        default="/tf",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=5.0,
    )

    arguments = parser.parse_args()

    contract_path = arguments.contract.expanduser().resolve()

    if not contract_path.is_file():
        raise SystemExit(
            f"FAIL: joint contract is missing: {contract_path}"
        )

    contract = load_json(contract_path)

    if contract.get("valid") is not True:
        raise SystemExit(
            "FAIL: joint-frame contract is invalid"
        )

    joints = sorted(
        contract["joints"],
        key=lambda record: int(record["sequence_index"]),
    )

    if len(joints) != EXPECTED_JOINT_COUNT:
        raise SystemExit(
            f"FAIL: expected 25 joints, found {len(joints)}"
        )

    joint_names = [
        record["joint_name"]
        for record in joints
    ]

    positions = [
        neutral_position(record["position_limit"])
        for record in joints
    ]

    expected_tf_pairs = {
        (
            record["parent_link"],
            record["child_link"],
        )
        for record in joints
    }

    rclpy.init()

    node = ValidatedTfPipelineTest(
        input_topic=arguments.input_topic,
        joint_state_topic=arguments.joint_state_topic,
        tf_topic=arguments.tf_topic,
        joint_names=joint_names,
        positions=positions,
        expected_tf_pairs=expected_tf_pairs,
    )

    failures: list[str] = []

    try:
        discovery_deadline = time.monotonic() + 5.0

        while (
            node.state_publisher.get_subscription_count() == 0
            and time.monotonic() < discovery_deadline
        ):
            rclpy.spin_once(node, timeout_sec=0.10)

        if node.state_publisher.get_subscription_count() == 0:
            raise SystemExit(
                "FAIL: HumanoidState adapter subscriber "
                "was not discovered"
            )

        end_time = time.monotonic() + arguments.duration

        while time.monotonic() < end_time:
            node.state_publisher.publish(
                node.make_valid_state()
            )
            rclpy.spin_once(node, timeout_sec=0.03)

        settle_deadline = time.monotonic() + 0.5

        while time.monotonic() < settle_deadline:
            rclpy.spin_once(node, timeout_sec=0.03)

        observed_expected_pairs = (
            node.observed_tf_pairs
            & expected_tf_pairs
        )

        missing_tf_pairs = sorted(
            expected_tf_pairs
            - node.observed_tf_pairs
        )

        forbidden_frames = {
            "world",
            "floating_base",
            "left_toe_link",
            "right_toe_link",
        }

        observed_frames = {
            frame
            for pair in node.observed_tf_pairs
            for frame in pair
        }

        forbidden_seen = sorted(
            forbidden_frames & observed_frames
        )

        if node.validated_joint_state_count <= 0:
            failures.append(
                "adapter produced no validated JointState"
            )

        if node.latest_joint_state is None:
            failures.append(
                "no validated JointState was captured"
            )
        else:
            output = node.latest_joint_state

            if list(output.name) != joint_names:
                failures.append(
                    "validated JointState order is not canonical"
                )

            if len(output.position) != 25:
                failures.append(
                    "validated position length is not 25"
                )

            if len(output.velocity) != 25:
                failures.append(
                    "validated velocity length is not 25"
                )

            if len(output.effort) != 0:
                failures.append(
                    "unavailable effort did not remain empty"
                )

            output_stamp_ns = stamp_to_nanoseconds(
                output.header.stamp
            )

            if output_stamp_ns <= 0:
                failures.append(
                    "validated JointState timestamp is invalid"
                )

        if missing_tf_pairs:
            failures.append(
                f"{len(missing_tf_pairs)} articulated "
                "transforms are missing"
            )

        if forbidden_seen:
            failures.append(
                "forbidden TF frames were observed: "
                + ", ".join(forbidden_seen)
            )

        print("============================================")
        print(" LAYER 03-02.16 VALIDATED TF PIPELINE")
        print("============================================")
        print(
            "Validated JointState messages : "
            f"{node.validated_joint_state_count}"
        )
        print(
            "Expected articulated TF pairs : "
            f"{len(expected_tf_pairs)}"
        )
        print(
            "Observed expected TF pairs     : "
            f"{len(observed_expected_pairs)}"
        )
        print(
            "Missing articulated TF pairs  : "
            f"{len(missing_tf_pairs)}"
        )
        print(
            "Forbidden frames observed      : "
            f"{len(forbidden_seen)}"
        )

        if missing_tf_pairs:
            print()
            print("Missing transforms:")

            for parent, child in missing_tf_pairs:
                print(f"  {parent} -> {child}")

        print()

        if failures:
            print("RESULT: FAIL")

            for failure in failures:
                print(f"- {failure}")

            raise SystemExit(1)

        print(
            "PASS: HumanoidState reached the validated adapter"
        )
        print(
            "PASS: canonical 25-joint JointState was published"
        )
        print(
            "PASS: all 25 articulated transforms were published"
        )
        print(
            "PASS: no world, floating-base, or toe frame "
            "was published"
        )
        print("============================================")

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
