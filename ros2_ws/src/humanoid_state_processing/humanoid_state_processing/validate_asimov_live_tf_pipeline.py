#!/usr/bin/env python3

"""Observe and validate the live Layer 03-02 MuJoCo-to-TF pipeline."""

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
from rclpy.parameter import Parameter
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import JointState
from tf2_msgs.msg import TFMessage


EXPECTED_JOINT_COUNT = 25
NANOSECONDS_PER_SECOND = 1_000_000_000


def stamp_to_nanoseconds(stamp: Any) -> int:
    return (
        int(stamp.sec) * NANOSECONDS_PER_SECOND
        + int(stamp.nanosec)
    )


def calculate_rate(times: list[float]) -> float:
    if len(times) < 2:
        return 0.0

    elapsed = times[-1] - times[0]
    return 0.0 if elapsed <= 0.0 else (len(times) - 1) / elapsed


class LiveValidator(Node):
    def __init__(
        self,
        *,
        use_sim_time: bool,
        state_topic: str,
        validated_topic: str,
        tf_topic: str,
        joint_names: tuple[str, ...],
        expected_tf_pairs: set[tuple[str, str]],
        max_transport_age_sec: float,
        max_joint_age_sec: float,
        max_source_skew_sec: float,
        future_tolerance_sec: float,
    ) -> None:
        super().__init__(
            "asimov_live_tf_pipeline_validator",
            parameter_overrides=[
                Parameter("use_sim_time", value=use_sim_time)
            ],
        )
        self.joint_names = joint_names
        self.expected_tf_pairs = expected_tf_pairs
        self.max_transport_age_sec = max_transport_age_sec
        self.max_joint_age_sec = max_joint_age_sec
        self.max_source_skew_sec = max_source_skew_sec
        self.future_tolerance_sec = future_tolerance_sec

        self.state_count = 0
        self.validated_count = 0
        self.invalid_state_flag_count = 0
        self.invalid_joint_contract_count = 0
        self.input_order_difference_count = 0
        self.invalid_numeric_count = 0
        self.stale_state_count = 0
        self.observer_clock_lag_count = 0
        self.excessive_skew_count = 0
        self.sequence_regression_count = 0
        self.joint_stamp_regression_count = 0
        self.maximum_transport_age_sec = 0.0
        self.maximum_observer_clock_lag_sec = 0.0
        self.maximum_reported_joint_age_sec = 0.0
        self.maximum_source_skew_sec = 0.0
        self.previous_sequence: int | None = None
        self.previous_joint_stamp_ns: int | None = None
        self.state_times: list[float] = []
        self.validated_times: list[float] = []
        self.input_stamps: set[int] = set()
        self.output_stamps: set[int] = set()
        self.tf_pairs: set[tuple[str, str]] = set()

        self.state_subscription = self.create_subscription(
            HumanoidState,
            state_topic,
            self._on_state,
            100,
        )
        self.validated_subscription = self.create_subscription(
            JointState,
            validated_topic,
            self._on_validated,
            100,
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

    def _on_state(self, message: HumanoidState) -> None:
        self.state_count += 1
        self.state_times.append(time.monotonic())

        if (
            not message.joint_state_valid
            or not message.imu_valid
            or not message.synchronized
        ):
            self.invalid_state_flag_count += 1

        names = tuple(message.joint_names)
        valid_name_set = (
            len(names) == EXPECTED_JOINT_COUNT
            and len(set(names)) == EXPECTED_JOINT_COUNT
            and set(names) == set(self.joint_names)
        )

        if (
            not valid_name_set
            or len(message.position) != EXPECTED_JOINT_COUNT
            or len(message.velocity) != EXPECTED_JOINT_COUNT
        ):
            self.invalid_joint_contract_count += 1
        elif names != self.joint_names:
            self.input_order_difference_count += 1

        if not all(math.isfinite(value) for value in message.position):
            self.invalid_numeric_count += 1

        if not all(math.isfinite(value) for value in message.velocity):
            self.invalid_numeric_count += 1

        sequence = int(message.sequence)

        if (
            self.previous_sequence is not None
            and sequence <= self.previous_sequence
        ):
            self.sequence_regression_count += 1

        self.previous_sequence = sequence
        joint_stamp_ns = stamp_to_nanoseconds(message.joint_stamp)

        if (
            self.previous_joint_stamp_ns is not None
            and joint_stamp_ns < self.previous_joint_stamp_ns
        ):
            self.joint_stamp_regression_count += 1

        self.previous_joint_stamp_ns = joint_stamp_ns
        self.input_stamps.add(joint_stamp_ns)
        transport_age_sec = (
            self.get_clock().now().nanoseconds - joint_stamp_ns
        ) / NANOSECONDS_PER_SECOND

        if transport_age_sec >= 0.0:
            self.maximum_transport_age_sec = max(
                self.maximum_transport_age_sec,
                transport_age_sec,
            )

        if transport_age_sec > self.max_transport_age_sec:
            self.stale_state_count += 1

        if transport_age_sec < -self.future_tolerance_sec:
            self.observer_clock_lag_count += 1
            self.maximum_observer_clock_lag_sec = max(
                self.maximum_observer_clock_lag_sec,
                -transport_age_sec,
            )

        reported_joint_age = float(message.joint_age_sec)
        source_skew = float(message.source_skew_sec)

        if math.isfinite(reported_joint_age):
            self.maximum_reported_joint_age_sec = max(
                self.maximum_reported_joint_age_sec,
                reported_joint_age,
            )

        if (
            not math.isfinite(reported_joint_age)
            or reported_joint_age < 0.0
            or reported_joint_age > self.max_joint_age_sec
        ):
            self.stale_state_count += 1

        if math.isfinite(source_skew):
            self.maximum_source_skew_sec = max(
                self.maximum_source_skew_sec,
                source_skew,
            )

        if (
            not math.isfinite(source_skew)
            or source_skew < 0.0
            or source_skew > self.max_source_skew_sec
        ):
            self.excessive_skew_count += 1

    def _on_validated(self, message: JointState) -> None:
        self.validated_count += 1
        self.validated_times.append(time.monotonic())

        if (
            tuple(message.name) != self.joint_names
            or len(message.position) != EXPECTED_JOINT_COUNT
            or len(message.velocity) != EXPECTED_JOINT_COUNT
        ):
            self.invalid_joint_contract_count += 1

        self.output_stamps.add(
            stamp_to_nanoseconds(message.header.stamp)
        )

    def _on_tf(self, message: TFMessage) -> None:
        for transform in message.transforms:
            self.tf_pairs.add(
                (
                    transform.header.frame_id.lstrip("/"),
                    transform.child_frame_id.lstrip("/"),
                )
            )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--contract", required=True, type=Path)
    parser.add_argument(
        "--state-topic",
        default="/humanoid/state/synchronized",
    )
    parser.add_argument(
        "--joint-state-topic",
        default="/humanoid/state/joint_states_validated",
    )
    parser.add_argument("--tf-topic", default="/tf")
    parser.add_argument("--duration", type=float, default=10.0)
    parser.add_argument("--minimum-samples", type=int, default=50)
    parser.add_argument("--minimum-rate-hz", type=float, default=5.0)
    parser.add_argument("--max-transport-age-sec", type=float, default=0.150)
    parser.add_argument("--max-joint-age-sec", type=float, default=0.100)
    parser.add_argument("--max-source-skew-sec", type=float, default=0.020)
    parser.add_argument("--future-tolerance-sec", type=float, default=0.050)
    parser.add_argument("--use-sim-time", action="store_true")
    args = parser.parse_args()

    contract = json.loads(
        args.contract.expanduser().read_text(encoding="utf-8")
    )
    joints = sorted(
        contract["joints"],
        key=lambda record: int(record["sequence_index"]),
    )
    names = tuple(record["joint_name"] for record in joints)
    expected_pairs = {
        (record["parent_link"], record["child_link"])
        for record in joints
    }

    rclpy.init()
    node = LiveValidator(
        use_sim_time=args.use_sim_time,
        state_topic=args.state_topic,
        validated_topic=args.joint_state_topic,
        tf_topic=args.tf_topic,
        joint_names=names,
        expected_tf_pairs=expected_pairs,
        max_transport_age_sec=args.max_transport_age_sec,
        max_joint_age_sec=args.max_joint_age_sec,
        max_source_skew_sec=args.max_source_skew_sec,
        future_tolerance_sec=args.future_tolerance_sec,
    )
    failures: list[str] = []

    try:
        end_time = time.monotonic() + args.duration

        while time.monotonic() < end_time:
            rclpy.spin_once(node, timeout_sec=0.05)

        state_rate = calculate_rate(node.state_times)
        validated_rate = calculate_rate(node.validated_times)
        matched_stamps = node.input_stamps & node.output_stamps
        observed_expected = node.tf_pairs & expected_pairs
        missing_pairs = sorted(expected_pairs - node.tf_pairs)
        forbidden_frames = {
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
        forbidden_seen = sorted(forbidden_frames & observed_frames)

        if node.state_count < args.minimum_samples:
            failures.append("insufficient live HumanoidState samples")

        if node.validated_count < args.minimum_samples:
            failures.append("insufficient validated JointState samples")

        if state_rate < args.minimum_rate_hz:
            failures.append("HumanoidState rate is below minimum")

        if validated_rate < args.minimum_rate_hz:
            failures.append("validated JointState rate is below minimum")

        counters = {
            "invalid state flags": node.invalid_state_flag_count,
            "invalid joint contract": node.invalid_joint_contract_count,
            "non-finite joint values": node.invalid_numeric_count,
            "stale/future state": node.stale_state_count,
            "excessive source skew": node.excessive_skew_count,
            "sequence regressions": node.sequence_regression_count,
            "joint-stamp regressions": node.joint_stamp_regression_count,
        }

        for name, count in counters.items():
            if count != 0:
                failures.append(f"{name}: {count}")

        if not matched_stamps:
            failures.append("no matching source/output timestamps")

        if missing_pairs:
            failures.append(f"{len(missing_pairs)} TF pairs are missing")

        if forbidden_seen:
            failures.append(
                "forbidden TF frames observed: "
                + ", ".join(forbidden_seen)
            )

        print("============================================")
        print(" LAYER 03-02.17 LIVE TF PIPELINE")
        print("============================================")
        print(f"Clock mode                  : {'simulation' if args.use_sim_time else 'system'}")
        print(f"Observation duration        : {args.duration:.3f} s")
        print(f"HumanoidState samples       : {node.state_count}")
        print(f"HumanoidState rate          : {state_rate:.3f} Hz")
        print(f"Validated JointState samples: {node.validated_count}")
        print(f"Validated JointState rate   : {validated_rate:.3f} Hz")
        print(f"Matching source timestamps  : {len(matched_stamps)}")
        print(f"Input order-remap samples   : {node.input_order_difference_count}")
        print(f"Expected TF pairs           : {len(expected_pairs)}")
        print(f"Observed expected TF pairs  : {len(observed_expected)}")
        print(f"Missing TF pairs            : {len(missing_pairs)}")
        print(f"Forbidden frames            : {len(forbidden_seen)}")
        print(f"Maximum transport age       : {node.maximum_transport_age_sec:.6f} s")
        print(f"Observer clock-lag samples  : {node.observer_clock_lag_count}")
        print(f"Maximum observer clock lag  : {node.maximum_observer_clock_lag_sec:.6f} s")
        print(f"Maximum reported joint age  : {node.maximum_reported_joint_age_sec:.6f} s")
        print(f"Maximum source skew         : {node.maximum_source_skew_sec:.6f} s")

        for name, count in counters.items():
            print(f"{name:<28}: {count}")

        if failures:
            print("\nRESULT: STOP")

            for failure in failures:
                print(f"- {failure}")

            raise SystemExit(1)

        print("\nPASS: live synchronized HumanoidState is continuous")
        print("PASS: canonical validated JointState is continuous")
        print("PASS: adapter preserved source joint timestamps")
        print("PASS: all 25 live articulated transforms were observed")
        print("PASS: no world, floating-base, or toe frame appeared")
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
