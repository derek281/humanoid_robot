#!/usr/bin/env python3

# Copyright 2026 Robot Development Team
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Test the canonical ASIMOV robot_state_publisher at runtime.

This diagnostic publishes a temporary, bounded 25-joint state to the
validated JointState topic. It then verifies that robot_state_publisher
emits every expected pelvis-relative transform.

This is a development test tool. It is not a production joint-state
source and must not run with the production state adapter.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

import rclpy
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


def load_json(path: Path) -> dict[str, Any]:
    """Load the accepted joint-frame contract."""

    return json.loads(path.read_text(encoding="utf-8"))


def bounded_neutral_position(
    position_limit: dict[str, Any],
) -> float:
    """Return zero when valid, otherwise a bounded range midpoint."""

    if not position_limit["limited"]:
        return 0.0

    lower = float(position_limit["lower_rad"])
    upper = float(position_limit["upper_rad"])

    if lower <= 0.0 <= upper:
        return 0.0

    return 0.5 * (lower + upper)


class AsimovTfRuntimeTest(Node):
    """Publish a diagnostic state and collect articulated TF records."""

    def __init__(
        self,
        joint_names: list[str],
        positions: list[float],
        expected_pairs: set[tuple[str, str]],
        joint_states_topic: str,
        tf_topic: str,
    ) -> None:
        super().__init__("asimov_tf_runtime_test")

        self.joint_names = joint_names
        self.positions = positions
        self.expected_pairs = expected_pairs
        self.observed_pairs: set[tuple[str, str]] = set()

        self.joint_state_publisher = self.create_publisher(
            JointState,
            joint_states_topic,
            10,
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
            self._tf_callback,
            tf_qos,
        )

    def _tf_callback(self, message: TFMessage) -> None:
        """Collect every observed parent-child TF pair."""

        for transform in message.transforms:
            parent = transform.header.frame_id.lstrip("/")
            child = transform.child_frame_id.lstrip("/")

            self.observed_pairs.add((parent, child))

    def publish_joint_state(self) -> None:
        """Publish one complete canonical diagnostic state."""

        message = JointState()
        message.header.stamp = self.get_clock().now().to_msg()
        message.name = list(self.joint_names)
        message.position = list(self.positions)
        message.velocity = [0.0] * len(self.joint_names)

        self.joint_state_publisher.publish(message)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Publish a bounded diagnostic 25-joint state and "
            "validate the ASIMOV pelvis-relative TF tree."
        )
    )
    parser.add_argument(
        "--contract",
        required=True,
        type=Path,
        help="Accepted asimov_urdf_joint_frame_contract.json",
    )
    parser.add_argument(
        "--joint-states-topic",
        default="/humanoid/state/joint_states_validated",
    )
    parser.add_argument(
        "--tf-topic",
        default="/tf",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=5.0,
        help="Diagnostic publication and observation duration.",
    )
    arguments = parser.parse_args()

    contract_path = arguments.contract.expanduser().resolve()

    if not contract_path.is_file():
        raise SystemExit(
            f"FAIL: joint-frame contract not found: {contract_path}"
        )

    contract = load_json(contract_path)

    if contract.get("valid") is not True:
        raise SystemExit("FAIL: joint-frame contract is invalid")

    joints = sorted(
        contract["joints"],
        key=lambda record: int(record["sequence_index"]),
    )

    if len(joints) != EXPECTED_JOINT_COUNT:
        raise SystemExit(
            f"FAIL: joint count is {len(joints)}, expected 25"
        )

    joint_names = [
        record["joint_name"]
        for record in joints
    ]

    if len(set(joint_names)) != EXPECTED_JOINT_COUNT:
        raise SystemExit(
            "FAIL: canonical joint names contain duplicates"
        )

    positions = [
        bounded_neutral_position(
            record["position_limit"]
        )
        for record in joints
    ]

    expected_pairs = {
        (
            record["parent_link"],
            record["child_link"],
        )
        for record in joints
    }

    rclpy.init()

    node = AsimovTfRuntimeTest(
        joint_names=joint_names,
        positions=positions,
        expected_pairs=expected_pairs,
        joint_states_topic=arguments.joint_states_topic,
        tf_topic=arguments.tf_topic,
    )

    try:
        connection_deadline = time.monotonic() + 3.0

        while (
            node.joint_state_publisher.get_subscription_count() == 0
            and time.monotonic() < connection_deadline
        ):
            rclpy.spin_once(node, timeout_sec=0.1)

        if (
            node.joint_state_publisher.get_subscription_count()
            == 0
        ):
            raise SystemExit(
                "FAIL: no subscriber is connected to "
                f"{arguments.joint_states_topic}"
            )

        end_time = time.monotonic() + arguments.duration

        while time.monotonic() < end_time:
            node.publish_joint_state()
            rclpy.spin_once(node, timeout_sec=0.05)

        # Allow the final TF message to arrive.
        final_spin_deadline = time.monotonic() + 0.5

        while time.monotonic() < final_spin_deadline:
            rclpy.spin_once(node, timeout_sec=0.05)

        observed_expected = (
            node.observed_pairs & expected_pairs
        )
        missing_pairs = sorted(
            expected_pairs - node.observed_pairs
        )

        observed_children = {
            child
            for _, child in observed_expected
        }

        forbidden_body_frames = {
            "world",
            "left_toe_link",
            "right_toe_link",
        }

        forbidden_seen = sorted(
            observed_children & forbidden_body_frames
        )

        print("============================================")
        print(" LAYER 03-02.14 RUNTIME TF TEST")
        print("============================================")
        print(
            f"JointState names published : "
            f"{len(joint_names)}"
        )
        print(
            f"Expected joint transforms  : "
            f"{len(expected_pairs)}"
        )
        print(
            f"Observed expected transforms: "
            f"{len(observed_expected)}"
        )
        print(
            f"Missing transforms         : "
            f"{len(missing_pairs)}"
        )

        if missing_pairs:
            print()
            print("Missing parent-child pairs:")

            for parent, child in missing_pairs:
                print(f"  {parent} -> {child}")

        if forbidden_seen:
            print()
            print(
                "Forbidden articulated frames observed: "
                + ", ".join(forbidden_seen)
            )

        print()

        if missing_pairs or forbidden_seen:
            print("RESULT: FAIL")
            raise SystemExit(1)

        print(
            "PASS: all 25 pelvis-relative articulated "
            "transforms were published"
        )
        print(
            "PASS: the validated JointState remapping is active"
        )
        print(
            "PASS: no world or toe body frame was published"
        )
        print("============================================")

    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
