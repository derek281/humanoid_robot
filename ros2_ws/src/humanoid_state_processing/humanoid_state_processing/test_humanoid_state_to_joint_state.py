#!/usr/bin/env python3

"""Deterministic runtime gate test for HumanoidState-to-JointState."""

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


EXPECTED_JOINT_COUNT = 25
NANOSECONDS_PER_SECOND = 1_000_000_000


def load_json(path: Path) -> dict[str, Any]:
    """Load the accepted canonical joint contract."""

    return json.loads(path.read_text(encoding="utf-8"))


def set_stamp(stamp: Any, nanoseconds: int) -> None:
    """Assign an integer nanosecond timestamp to a ROS Time message."""

    stamp.sec = int(
        nanoseconds // NANOSECONDS_PER_SECOND
    )
    stamp.nanosec = int(
        nanoseconds % NANOSECONDS_PER_SECOND
    )


def neutral_position(
    position_limit: dict[str, Any],
) -> float:
    """Return zero when valid, otherwise the bounded midpoint."""

    if not position_limit["limited"]:
        return 0.0

    lower = float(position_limit["lower_rad"])
    upper = float(position_limit["upper_rad"])

    if lower <= 0.0 <= upper:
        return 0.0

    return 0.5 * (lower + upper)


class AdapterGateTest(Node):
    """Publish controlled test inputs and capture adapter output."""

    def __init__(
        self,
        input_topic: str,
        output_topic: str,
        joint_names: list[str],
        positions: list[float],
    ) -> None:
        super().__init__(
            "humanoid_state_to_joint_state_gate_test"
        )

        self.joint_names = joint_names
        self.positions = positions
        self.sequence = 0

        self.output_count = 0
        self.latest_output: JointState | None = None

        self.publisher = self.create_publisher(
            HumanoidState,
            input_topic,
            10,
        )

        self.subscription = self.create_subscription(
            JointState,
            output_topic,
            self.on_output,
            10,
        )

    def on_output(self, message: JointState) -> None:
        """Store every accepted adapter output."""

        self.output_count += 1
        self.latest_output = message

    def make_message(
        self,
        *,
        synchronized: bool = True,
        stale: bool = False,
        wrong_order: bool = False,
    ) -> HumanoidState:
        """Create one controlled HumanoidState test message."""

        message = HumanoidState()

        now_ns = self.get_clock().now().nanoseconds
        source_ns = (
            now_ns - NANOSECONDS_PER_SECOND
            if stale
            else now_ns
        )

        set_stamp(message.header.stamp, now_ns)
        message.header.frame_id = "pelvis_link"

        set_stamp(message.joint_stamp, source_ns)
        set_stamp(message.imu_stamp, source_ns)

        self.sequence += 1
        message.sequence = self.sequence

        message.joint_age_sec = 1.0 if stale else 0.0
        message.imu_age_sec = 1.0 if stale else 0.0
        message.source_skew_sec = 0.0

        names = list(self.joint_names)

        if wrong_order:
            names[0], names[1] = names[1], names[0]

        message.joint_names = names
        message.position = list(self.positions)
        message.velocity = [0.0] * EXPECTED_JOINT_COUNT

        # Unavailable effort must remain explicitly unavailable.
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
        message.synchronized = synchronized

        return message


def publish_phase(
    node: AdapterGateTest,
    duration_sec: float,
    *,
    synchronized: bool = True,
    stale: bool = False,
    wrong_order: bool = False,
) -> None:
    """Publish one test category repeatedly for a bounded interval."""

    deadline = time.monotonic() + duration_sec

    while time.monotonic() < deadline:
        node.publisher.publish(
            node.make_message(
                synchronized=synchronized,
                stale=stale,
                wrong_order=wrong_order,
            )
        )

        rclpy.spin_once(node, timeout_sec=0.03)


def settle(
    node: AdapterGateTest,
    duration_sec: float = 0.20,
) -> None:
    """Allow messages already in transit to arrive."""

    deadline = time.monotonic() + duration_sec

    while time.monotonic() < deadline:
        rclpy.spin_once(node, timeout_sec=0.02)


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
        "--output-topic",
        default=(
            "/test/humanoid/state/"
            "joint_states_validated"
        ),
    )

    arguments = parser.parse_args()

    contract_path = arguments.contract.expanduser().resolve()

    if not contract_path.is_file():
        raise SystemExit(
            f"FAIL: contract is missing: {contract_path}"
        )

    contract = load_json(contract_path)

    if contract.get("valid") is not True:
        raise SystemExit(
            "FAIL: canonical joint contract is invalid"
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

    rclpy.init()

    node = AdapterGateTest(
        input_topic=arguments.input_topic,
        output_topic=arguments.output_topic,
        joint_names=joint_names,
        positions=positions,
    )

    failures: list[str] = []

    try:
        discovery_deadline = time.monotonic() + 5.0

        while (
            node.publisher.get_subscription_count() == 0
            and time.monotonic() < discovery_deadline
        ):
            rclpy.spin_once(node, timeout_sec=0.10)

        if node.publisher.get_subscription_count() == 0:
            raise SystemExit(
                "FAIL: adapter input subscriber was not discovered"
            )

        # Phase 1: valid synchronized input must pass.
        publish_phase(node, 1.0)
        settle(node)

        valid_output_count = node.output_count

        if valid_output_count <= 0:
            failures.append(
                "valid synchronized state produced no output"
            )

        if node.latest_output is None:
            failures.append(
                "no JointState output was captured"
            )
        else:
            output = node.latest_output

            if list(output.name) != joint_names:
                failures.append(
                    "output joint order is not canonical"
                )

            if len(output.position) != 25:
                failures.append(
                    "output position array is not length 25"
                )

            if len(output.velocity) != 25:
                failures.append(
                    "output velocity array is not length 25"
                )

            if len(output.effort) != 0:
                failures.append(
                    "unavailable effort did not become empty"
                )

        # Phase 2: unsynchronized input must be rejected.
        baseline = node.output_count

        publish_phase(
            node,
            0.5,
            synchronized=False,
        )
        settle(node)

        unsynchronized_delta = (
            node.output_count - baseline
        )

        if unsynchronized_delta != 0:
            failures.append(
                "unsynchronized input produced output"
            )

        # Phase 3: stale input must be rejected.
        baseline = node.output_count

        publish_phase(
            node,
            0.5,
            stale=True,
        )
        settle(node)

        stale_delta = node.output_count - baseline

        if stale_delta != 0:
            failures.append(
                "stale input produced output"
            )

        # Phase 4: the exact name set in another order must
        # be accepted and remapped into canonical output order.
        baseline = node.output_count

        publish_phase(
            node,
            0.5,
            wrong_order=True,
        )
        settle(node)

        wrong_order_delta = (
            node.output_count - baseline
        )

        if wrong_order_delta <= 0:
            failures.append(
                "reordered exact-name-set input produced no output"
            )
        elif (
            node.latest_output is None
            or list(node.latest_output.name) != joint_names
        ):
            failures.append(
                "reordered input was not restored to "
                "canonical output order"
            )

        print("============================================")
        print(" LAYER 03-02.15 ADAPTER GATE TEST")
        print("============================================")
        print(
            f"Valid output count           : "
            f"{valid_output_count}"
        )
        print(
            f"Unsynchronized output delta : "
            f"{unsynchronized_delta}"
        )
        print(
            f"Stale output delta          : "
            f"{stale_delta}"
        )
        print(
            f"Reordered-input output delta: "
            f"{wrong_order_delta}"
        )
        print()

        if failures:
            print("RESULT: FAIL")

            for failure in failures:
                print(f"- {failure}")

            raise SystemExit(1)

        print(
            "PASS: valid synchronized state was published"
        )
        print(
            "PASS: unsynchronized state was rejected"
        )
        print(
            "PASS: stale state was rejected"
        )
        print(
            "PASS: reordered exact name set was remapped"
        )
        print(
            "PASS: unavailable effort remained unavailable"
        )
        print("============================================")

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
