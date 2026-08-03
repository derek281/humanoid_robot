#!/usr/bin/env python3

"""Validate the live ASIMOV synchronized-state-to-TF pipeline.

Unlike the earlier deterministic tests, this tool publishes no state.
It only observes the real Layer 03-01 aggregator, validated JointState
adapter, and robot_state_publisher outputs.

The validator never commands the robot and never consumes F/T data.
"""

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
    """Load one UTF-8 JSON contract."""

    return json.loads(path.read_text(encoding="utf-8"))


def stamp_to_nanoseconds(stamp: Any) -> int:
    """Convert a ROS Time message into integer nanoseconds."""

    return (
        int(stamp.sec) * NANOSECONDS_PER_SECOND
        + int(stamp.nanosec)
    )


def calculate_rate(reception_times: list[float]) -> float:
    """Calculate a local reception rate from monotonic times."""

    if len(reception_times) < 2:
        return 0.0

    elapsed = reception_times[-1] - reception_times[0]

    if elapsed <= 0.0:
        return 0.0

    return (
        len(reception_times) - 1
    ) / elapsed


class LiveTfPipelineValidator(Node):
    """Observe live synchronized state, validated JointState and TF."""

    def __init__(
        self,
        *,
        use_sim_time: bool,
        state_topic: str,
        joint_state_topic: str,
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
                Parameter(
                    "use_sim_time",
                    value=use_sim_time,
                )
            ],
        )

        self.joint_names = joint_names
        self.expected_tf_pairs = expected_tf_pairs

        self.max_transport_age_sec = max_transport_age_sec
        self.max_joint_age_sec = max_joint_age_sec
        self.max_source_skew_sec = max_source_skew_sec
        self.future_tolerance_sec = future_tolerance_sec

        self.state_count = 0
        self.validated_joint_state_count = 0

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

        self.state_reception_times: list[float] = []
        self.joint_state_reception_times: list[float] = []

        self.input_joint_stamps: set[int] = set()
        self.output_joint_stamps: set[int] = set()

        self.observed_tf_pairs: set[
            tuple[str, str]
        ] = set()

        state_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=100,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        tf_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=200,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.state_subscription = self.create_subscription(
            HumanoidState,
            state_topic,
            self.on_state,
            state_qos,
        )

        self.joint_state_subscription = self.create_subscription(
            JointState,
            joint_state_topic,
            self.on_joint_state,
            state_qos,
        )

        self.tf_subscription = self.create_subscription(
            TFMessage,
            tf_topic,
            self.on_tf,
            tf_qos,
        )

    def on_state(self, message: HumanoidState) -> None:
        """Validate one live synchronized state message."""

        self.state_count += 1
        self.state_reception_times.append(time.monotonic())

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

        finite_position = all(
            math.isfinite(value)
            for value in message.position
        )
        finite_velocity = all(
            math.isfinite(value)
            for value in message.velocity
        )

        if not finite_position or not finite_velocity:
            self.invalid_numeric_count += 1

        sequence = int(message.sequence)

        if (
            self.previous_sequence is not None
            and sequence <= self.previous_sequence
        ):
            self.sequence_regression_count += 1

        self.previous_sequence = sequence

        joint_stamp_ns = stamp_to_nanoseconds(
            message.joint_stamp
        )

        if (
            self.previous_joint_stamp_ns is not None
            and joint_stamp_ns
            < self.previous_joint_stamp_ns
        ):
            self.joint_stamp_regression_count += 1

        self.previous_joint_stamp_ns = joint_stamp_ns
        self.input_joint_stamps.add(joint_stamp_ns)

        now_ns = self.get_clock().now().nanoseconds

        transport_age_sec = (
            now_ns - joint_stamp_ns
        ) / NANOSECONDS_PER_SECOND

        if math.isfinite(transport_age_sec):
            self.maximum_transport_age_sec = max(
                self.maximum_transport_age_sec,
                transport_age_sec,
            )

        if transport_age_sec > self.max_transport_age_sec:
            self.stale_state_count += 1

        if transport_age_sec < -self.future_tolerance_sec:
            # A separate observer using simulation time may receive
            # the stamped state callback before it processes the
            # corresponding /clock callback. Record this scheduling
            # effect, but do not classify the source state as stale.
            self.observer_clock_lag_count += 1
            self.maximum_observer_clock_lag_sec = max(
                self.maximum_observer_clock_lag_sec,
                -transport_age_sec,
            )

        reported_joint_age = float(
            message.joint_age_sec
        )
        source_skew = float(message.source_skew_sec)

        if math.isfinite(reported_joint_age):
            self.maximum_reported_joint_age_sec = max(
                self.maximum_reported_joint_age_sec,
                reported_joint_age,
            )

        if (
            not math.isfinite(reported_joint_age)
            or reported_joint_age < 0.0
            or reported_joint_age
            > self.max_joint_age_sec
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
            or source_skew
            > self.max_source_skew_sec
        ):
            self.excessive_skew_count += 1

    def on_joint_state(
        self,
        message: JointState,
    ) -> None:
        """Validate one adapter-produced JointState message."""

        self.validated_joint_state_count += 1
        self.joint_state_reception_times.append(
            time.monotonic()
        )

        if (
            tuple(message.name) != self.joint_names
            or len(message.position)
            != EXPECTED_JOINT_COUNT
            or len(message.velocity)
            != EXPECTED_JOINT_COUNT
        ):
            self.invalid_joint_contract_count += 1

        stamp_ns = stamp_to_nanoseconds(
            message.header.stamp
        )

        self.output_joint_stamps.add(stamp_ns)

    def on_tf(self, message: TFMessage) -> None:
        """Collect observed parent-child TF pairs."""

        for transform in message.transforms:
            parent = transform.header.frame_id.lstrip("/")
            child = transform.child_frame_id.lstrip("/")

            self.observed_tf_pairs.add((parent, child))


def main() -> None:
    """Run the bounded live-pipeline observation."""

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--contract",
        required=True,
        type=Path,
    )
    parser.add_argument(
        "--state-topic",
        default="/humanoid/state/synchronized",
    )
    parser.add_argument(
        "--joint-state-topic",
        default=(
            "/humanoid/state/"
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
        default=10.0,
    )
    parser.add_argument(
        "--minimum-samples",
        type=int,
        default=50,
    )
    parser.add_argument(
        "--minimum-rate-hz",
        type=float,
        default=5.0,
    )
    parser.add_argument(
        "--max-transport-age-sec",
        type=float,
        default=0.150,
    )
    parser.add_argument(
        "--max-joint-age-sec",
        type=float,
        default=0.100,
    )
    parser.add_argument(
        "--max-source-skew-sec",
        type=float,
        default=0.020,
    )
    parser.add_argument(
        "--future-tolerance-sec",
        type=float,
        default=0.050,
    )
    parser.add_argument(
        "--use-sim-time",
        action="store_true",
    )

    arguments = parser.parse_args()

    if arguments.duration <= 0.0:
        raise SystemExit(
            "STOP: duration must be positive"
        )

    if arguments.minimum_samples <= 0:
        raise SystemExit(
            "STOP: minimum-samples must be positive"
        )

    contract_path = arguments.contract.expanduser().resolve()

    if not contract_path.is_file():
        raise SystemExit(
            f"STOP: joint contract is missing: {contract_path}"
        )

    contract = load_json(contract_path)

    if contract.get("valid") is not True:
        raise SystemExit(
            "STOP: joint-frame contract is invalid"
        )

    joints = sorted(
        contract["joints"],
        key=lambda record: int(record["sequence_index"]),
    )

    if len(joints) != EXPECTED_JOINT_COUNT:
        raise SystemExit(
            f"STOP: expected 25 joints, found {len(joints)}"
        )

    joint_names = tuple(
        record["joint_name"]
        for record in joints
    )

    expected_tf_pairs = {
        (
            record["parent_link"],
            record["child_link"],
        )
        for record in joints
    }

    rclpy.init()

    node = LiveTfPipelineValidator(
        use_sim_time=arguments.use_sim_time,
        state_topic=arguments.state_topic,
        joint_state_topic=arguments.joint_state_topic,
        tf_topic=arguments.tf_topic,
        joint_names=joint_names,
        expected_tf_pairs=expected_tf_pairs,
        max_transport_age_sec=(
            arguments.max_transport_age_sec
        ),
        max_joint_age_sec=arguments.max_joint_age_sec,
        max_source_skew_sec=(
            arguments.max_source_skew_sec
        ),
        future_tolerance_sec=(
            arguments.future_tolerance_sec
        ),
    )

    failures: list[str] = []

    try:
        discovery_deadline = time.monotonic() + 5.0

        while (
            node.count_publishers(arguments.state_topic) == 0
            and time.monotonic() < discovery_deadline
        ):
            rclpy.spin_once(node, timeout_sec=0.10)

        if node.count_publishers(arguments.state_topic) == 0:
            raise SystemExit(
                "STOP: no live HumanoidState publisher found on "
                f"{arguments.state_topic}"
            )

        end_time = time.monotonic() + arguments.duration

        while time.monotonic() < end_time:
            rclpy.spin_once(node, timeout_sec=0.05)

        state_rate_hz = calculate_rate(
            node.state_reception_times
        )
        joint_state_rate_hz = calculate_rate(
            node.joint_state_reception_times
        )

        observed_expected_tf_pairs = (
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

        matched_timestamps = (
            node.input_joint_stamps
            & node.output_joint_stamps
        )

        if node.state_count < arguments.minimum_samples:
            failures.append(
                "insufficient live HumanoidState samples"
            )

        if (
            node.validated_joint_state_count
            < arguments.minimum_samples
        ):
            failures.append(
                "insufficient validated JointState samples"
            )

        if state_rate_hz < arguments.minimum_rate_hz:
            failures.append(
                "HumanoidState rate is below minimum"
            )

        if joint_state_rate_hz < arguments.minimum_rate_hz:
            failures.append(
                "validated JointState rate is below minimum"
            )

        counters = {
            "invalid state flags":
                node.invalid_state_flag_count,
            "invalid joint contract":
                node.invalid_joint_contract_count,
            "non-finite joint values":
                node.invalid_numeric_count,
            "stale/future state":
                node.stale_state_count,
            "excessive source skew":
                node.excessive_skew_count,
            "sequence regressions":
                node.sequence_regression_count,
            "joint-stamp regressions":
                node.joint_stamp_regression_count,
        }

        for name, count in counters.items():
            if count != 0:
                failures.append(
                    f"{name}: {count}"
                )

        if not matched_timestamps:
            failures.append(
                "no adapter output timestamp matched "
                "an observed input joint timestamp"
            )

        if missing_tf_pairs:
            failures.append(
                f"{len(missing_tf_pairs)} articulated "
                "TF pairs are missing"
            )

        if forbidden_seen:
            failures.append(
                "forbidden TF frames observed: "
                + ", ".join(forbidden_seen)
            )

        print("============================================")
        print(" LAYER 03-02.17 LIVE TF PIPELINE")
        print("============================================")
        print(
            f"Clock mode                  : "
            f"{'simulation' if arguments.use_sim_time else 'system'}"
        )
        print(
            f"Observation duration        : "
            f"{arguments.duration:.3f} s"
        )
        print(
            f"HumanoidState samples       : "
            f"{node.state_count}"
        )
        print(
            f"HumanoidState rate          : "
            f"{state_rate_hz:.3f} Hz"
        )
        print(
            f"Validated JointState samples: "
            f"{node.validated_joint_state_count}"
        )
        print(
            f"Validated JointState rate   : "
            f"{joint_state_rate_hz:.3f} Hz"
        )
        print(
            f"Matching source timestamps  : "
            f"{len(matched_timestamps)}"
        )
        print(
            f"Input order-remap samples   : "
            f"{node.input_order_difference_count}"
        )
        print(
            f"Expected TF pairs           : "
            f"{len(expected_tf_pairs)}"
        )
        print(
            f"Observed expected TF pairs  : "
            f"{len(observed_expected_tf_pairs)}"
        )
        print(
            f"Missing TF pairs            : "
            f"{len(missing_tf_pairs)}"
        )
        print(
            f"Forbidden frames            : "
            f"{len(forbidden_seen)}"
        )
        print(
            f"Maximum transport age       : "
            f"{node.maximum_transport_age_sec:.6f} s"
        )
        print(
            f"Observer clock-lag samples  : "
            f"{node.observer_clock_lag_count}"
        )
        print(
            f"Maximum observer clock lag  : "
            f"{node.maximum_observer_clock_lag_sec:.6f} s"
        )
        print(
            f"Maximum reported joint age  : "
            f"{node.maximum_reported_joint_age_sec:.6f} s"
        )
        print(
            f"Maximum source skew         : "
            f"{node.maximum_source_skew_sec:.6f} s"
        )

        for name, count in counters.items():
            print(f"{name:<28}: {count}")

        print()

        if failures:
            print("RESULT: STOP")

            for failure in failures:
                print(f"- {failure}")

            raise SystemExit(1)

        print(
            "PASS: live synchronized HumanoidState is continuous"
        )
        print(
            "PASS: canonical validated JointState is continuous"
        )
        print(
            "PASS: adapter preserved source joint timestamps"
        )
        print(
            "PASS: all 25 live articulated transforms were observed"
        )
        print(
            "PASS: no world, floating-base, or toe frame appeared"
        )
        print("============================================")

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
