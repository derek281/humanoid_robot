#!/usr/bin/env python3

"""Deterministic acceptance test for the canonical JointState adapter."""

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
from sensor_msgs.msg import JointState


NANOSECONDS_PER_SECOND = 1_000_000_000
EXPECTED_JOINT_COUNT = 25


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


class AdapterTest(Node):
    def __init__(
        self,
        input_topic: str,
        output_topic: str,
    ) -> None:
        super().__init__("humanoid_state_to_joint_state_test")
        self.publisher = self.create_publisher(
            HumanoidState,
            input_topic,
            10,
        )
        self.subscription = self.create_subscription(
            JointState,
            output_topic,
            self._on_output,
            10,
        )
        self.output_count = 0
        self.latest_output: JointState | None = None
        self.sequence = 0

    def _on_output(self, message: JointState) -> None:
        self.output_count += 1
        self.latest_output = message

    def make_state(
        self,
        names: list[str],
        positions: list[float],
        *,
        synchronized: bool = True,
        stale: bool = False,
    ) -> HumanoidState:
        message = HumanoidState()
        now_ns = self.get_clock().now().nanoseconds
        sample_ns = now_ns - (
            NANOSECONDS_PER_SECOND if stale else 0
        )

        self.sequence += 1
        message.sequence = self.sequence
        set_stamp(message.header.stamp, now_ns)
        message.header.frame_id = "pelvis_link"
        set_stamp(message.joint_stamp, sample_ns)
        set_stamp(message.imu_stamp, sample_ns)
        message.joint_age_sec = 1.0 if stale else 0.0
        message.imu_age_sec = 1.0 if stale else 0.0
        message.source_skew_sec = 0.0
        message.joint_names = names
        message.position = positions
        message.velocity = [0.0] * EXPECTED_JOINT_COUNT
        message.effort = [math.nan] * EXPECTED_JOINT_COUNT
        message.effort_valid = False
        message.pelvis_orientation.w = 1.0
        message.pelvis_linear_acceleration.z = 9.80665
        message.joint_state_valid = True
        message.imu_valid = True
        message.synchronized = synchronized
        return message


def publish_phase(
    node: AdapterTest,
    message: HumanoidState,
    duration_sec: float = 0.5,
) -> int:
    before = node.output_count
    deadline = time.monotonic() + duration_sec

    while time.monotonic() < deadline:
        node.publisher.publish(message)
        rclpy.spin_once(node, timeout_sec=0.02)

    return node.output_count - before


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--contract", required=True, type=Path)
    parser.add_argument(
        "--input-topic",
        default="/test/humanoid/state/synchronized",
    )
    parser.add_argument(
        "--output-topic",
        default=(
            "/test/humanoid/state/joint_states_validated"
        ),
    )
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

    rclpy.init()
    node = AdapterTest(args.input_topic, args.output_topic)
    failures: list[str] = []

    try:
        discovery_deadline = time.monotonic() + 5.0

        while (
            node.publisher.get_subscription_count() == 0
            and time.monotonic() < discovery_deadline
        ):
            rclpy.spin_once(node, timeout_sec=0.1)

        if node.publisher.get_subscription_count() == 0:
            raise SystemExit("STOP: adapter subscriber not discovered")

        valid_delta = publish_phase(
            node,
            node.make_state(names, positions),
        )
        unsynchronized_delta = publish_phase(
            node,
            node.make_state(
                names,
                positions,
                synchronized=False,
            ),
        )
        stale_delta = publish_phase(
            node,
            node.make_state(
                names,
                positions,
                stale=True,
            ),
        )

        reversed_names = list(reversed(names))
        reversed_positions = list(reversed(positions))
        remapped_delta = publish_phase(
            node,
            node.make_state(
                reversed_names,
                reversed_positions,
            ),
        )

        if valid_delta <= 0:
            failures.append("valid synchronized state produced no output")

        if unsynchronized_delta != 0:
            failures.append("unsynchronized state produced output")

        if stale_delta != 0:
            failures.append("stale state produced output")

        if remapped_delta <= 0:
            failures.append("reordered exact-name-set state produced no output")

        if node.latest_output is None:
            failures.append("no output message was captured")
        else:
            if list(node.latest_output.name) != names:
                failures.append("output order is not canonical")

            if len(node.latest_output.effort) != 0:
                failures.append("unavailable effort did not remain empty")

        print("============================================")
        print(" LAYER 03-02 ADAPTER TEST")
        print("============================================")
        print(f"Valid output delta          : {valid_delta}")
        print(f"Unsynchronized output delta : {unsynchronized_delta}")
        print(f"Stale output delta          : {stale_delta}")
        print(f"Remapped output delta       : {remapped_delta}")

        if failures:
            print("RESULT: STOP")

            for failure in failures:
                print(f"- {failure}")

            raise SystemExit(1)

        print("PASS: valid synchronized state published")
        print("PASS: unsynchronized state rejected")
        print("PASS: stale state rejected")
        print("PASS: exact name set remapped to canonical order")
        print("PASS: unavailable effort remained unavailable")
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
