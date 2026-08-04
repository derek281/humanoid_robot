#!/usr/bin/env python3

"""End-to-end deterministic HumanoidState-to-articulated-TF test."""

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
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import JointState
from tf2_msgs.msg import TFMessage


EXPECTED_JOINT_COUNT = 25
NANOSECONDS_PER_SECOND = 1_000_000_000


def set_stamp(stamp: Any, nanoseconds: int) -> None:
    stamp.sec = int(nanoseconds // NANOSECONDS_PER_SECOND)
    stamp.nanosec = int(nanoseconds % NANOSECONDS_PER_SECOND)


def neutral_position(record: dict[str, Any]) -> float:
    limit = record["position_limit"]

    if not limit["limited"]:
        return 0.0

    lower = float(limit["lower_rad"])
    upper = float(limit["upper_rad"])

    if lower <= 0.0 <= upper:
        return 0.0

    return 0.5 * (lower + upper)


class PipelineTest(Node):
    def __init__(
        self,
        input_topic: str,
        validated_topic: str,
        tf_topic: str,
        names: list[str],
        positions: list[float],
    ) -> None:
        super().__init__("asimov_validated_tf_pipeline_test")
        self.names = names
        self.positions = positions
        self.sequence = 0
        self.validated_count = 0
        self.latest_validated: JointState | None = None
        self.tf_pairs: set[tuple[str, str]] = set()
        self.publisher = self.create_publisher(
            HumanoidState,
            input_topic,
            10,
        )
        self.validated_subscription = self.create_subscription(
            JointState,
            validated_topic,
            self._on_validated,
            10,
        )
        tf_qos = QoSProfile(
            depth=200,
            reliability=ReliabilityPolicy.BEST_EFFORT,
        )
        self.tf_subscription = self.create_subscription(
            TFMessage,
            tf_topic,
            self._on_tf,
            tf_qos,
        )

    def _on_validated(self, message: JointState) -> None:
        self.validated_count += 1
        self.latest_validated = message

    def _on_tf(self, message: TFMessage) -> None:
        for transform in message.transforms:
            self.tf_pairs.add(
                (
                    transform.header.frame_id.lstrip("/"),
                    transform.child_frame_id.lstrip("/"),
                )
            )

    def make_state(self) -> HumanoidState:
        message = HumanoidState()
        now_ns = self.get_clock().now().nanoseconds
        self.sequence += 1
        set_stamp(message.header.stamp, now_ns)
        message.header.frame_id = "pelvis_link"
        set_stamp(message.joint_stamp, now_ns)
        set_stamp(message.imu_stamp, now_ns)
        message.sequence = self.sequence
        message.joint_age_sec = 0.0
        message.imu_age_sec = 0.0
        message.source_skew_sec = 0.0
        message.joint_names = list(reversed(self.names))
        message.position = list(reversed(self.positions))
        message.velocity = [0.0] * EXPECTED_JOINT_COUNT
        message.effort = [math.nan] * EXPECTED_JOINT_COUNT
        message.effort_valid = False
        message.pelvis_orientation.w = 1.0
        message.pelvis_linear_acceleration.z = 9.80665
        message.joint_state_valid = True
        message.imu_valid = True
        message.synchronized = True
        return message


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--contract", required=True, type=Path)
    parser.add_argument(
        "--input-topic",
        default="/test/humanoid/state/synchronized",
    )
    parser.add_argument(
        "--joint-state-topic",
        default=(
            "/test/humanoid/state/joint_states_validated"
        ),
    )
    parser.add_argument("--tf-topic", default="/tf")
    parser.add_argument("--duration", type=float, default=5.0)
    args = parser.parse_args()

    contract = json.loads(
        args.contract.expanduser().read_text(encoding="utf-8")
    )
    joints = sorted(
        contract["joints"],
        key=lambda record: int(record["sequence_index"]),
    )
    names = [record["joint_name"] for record in joints]
    positions = [neutral_position(record) for record in joints]
    expected_pairs = {
        (record["parent_link"], record["child_link"])
        for record in joints
    }

    rclpy.init()
    node = PipelineTest(
        args.input_topic,
        args.joint_state_topic,
        args.tf_topic,
        names,
        positions,
    )

    try:
        deadline = time.monotonic() + args.duration

        while time.monotonic() < deadline:
            node.publisher.publish(node.make_state())
            rclpy.spin_once(node, timeout_sec=0.03)

        missing = sorted(expected_pairs - node.tf_pairs)
        forbidden = {
            "world",
            "floating_base",
            "left_toe_link",
            "right_toe_link",
        }
        observed_frames = {
            frame
            for pair in node.tf_pairs
            for frame in pair
        }
        forbidden_seen = sorted(forbidden & observed_frames)
        failures: list[str] = []

        if node.validated_count <= 0:
            failures.append("no validated JointState was observed")

        if (
            node.latest_validated is None
            or list(node.latest_validated.name) != names
        ):
            failures.append("validated output is not canonical")

        if missing:
            failures.append(f"{len(missing)} expected TF pairs are missing")

        if forbidden_seen:
            failures.append(
                "forbidden frames observed: "
                + ", ".join(forbidden_seen)
            )

        print("============================================")
        print(" LAYER 03-02 VALIDATED TF PIPELINE")
        print("============================================")
        print(f"Validated JointState messages: {node.validated_count}")
        print(f"Expected articulated TF pairs: {len(expected_pairs)}")
        print(f"Observed expected TF pairs    : {len(expected_pairs & node.tf_pairs)}")
        print(f"Missing articulated TF pairs : {len(missing)}")
        print(f"Forbidden frames observed     : {len(forbidden_seen)}")

        if failures:
            print("RESULT: STOP")

            for failure in failures:
                print(f"- {failure}")

            raise SystemExit(1)

        print("PASS: HumanoidState reached the validated adapter")
        print("PASS: canonical 25-joint JointState was published")
        print("PASS: all 25 articulated transforms were published")
        print("PASS: no world, floating-base, or toe frame was published")
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
