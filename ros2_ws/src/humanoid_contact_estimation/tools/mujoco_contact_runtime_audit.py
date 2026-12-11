#!/usr/bin/env python3
"""
Layer 03-04.29 runtime audit with correct timestamp semantics.

Repeated source timestamps are permitted because a fixed-rate aggregator may
publish a new output sequence while the cached sensor snapshot is unchanged.
Backward timestamps are never permitted. Output sequences must strictly
increase.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from collections import Counter
from pathlib import Path
from typing import Any

import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from humanoid_control_msgs.msg import ContactState, HumanoidState
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)


def stamp_to_ns(stamp: Any) -> int:
    return int(stamp.sec) * 1_000_000_000 + int(stamp.nanosec)


def nondecreasing(values: list[int]) -> bool:
    return (
        len(values) >= 2
        and all(current >= previous for previous, current in zip(values, values[1:]))
    )


def strictly_increasing(values: list[int]) -> bool:
    return (
        len(values) >= 2
        and all(current > previous for previous, current in zip(values, values[1:]))
    )


def repeated_count(values: list[int]) -> int:
    return sum(
        current == previous
        for previous, current in zip(values, values[1:])
    )


def frequency_hz(arrivals: list[float]) -> float:
    if len(arrivals) < 2:
        return 0.0
    duration = arrivals[-1] - arrivals[0]
    return (len(arrivals) - 1) / duration if duration > 0.0 else 0.0


class RuntimeAuditNode(Node):
    def __init__(self, input_topic: str, output_topic: str) -> None:
        super().__init__("layer_03_04_29_runtime_audit")

        qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=1000,
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.input_stamps: list[int] = []
        self.input_sequences: list[int] = []
        self.input_arrivals: list[float] = []
        self.invalid_inputs = 0
        self.bad_input_dimensions = 0
        self.nonfinite_inputs = 0

        self.output_source_stamps: list[int] = []
        self.output_sequences: list[int] = []
        self.output_arrivals: list[float] = []
        self.invalid_output_values = 0
        self.valid_output_count = 0
        self.double_support_count = 0
        self.support_modes: Counter[int] = Counter()
        self.status_messages: Counter[str] = Counter()

        self.diagnostic_messages = 0
        self.latest_diagnostic: dict[str, str] = {}
        self.model_errors: Counter[str] = Counter()

        self.create_subscription(
            HumanoidState,
            input_topic,
            self._input_callback,
            qos,
        )
        self.create_subscription(
            ContactState,
            output_topic,
            self._output_callback,
            qos,
        )
        self.create_subscription(
            DiagnosticArray,
            "/diagnostics",
            self._diagnostic_callback,
            qos,
        )

    def _input_callback(self, message: HumanoidState) -> None:
        self.input_arrivals.append(time.monotonic())
        self.input_stamps.append(stamp_to_ns(message.header.stamp))
        self.input_sequences.append(int(message.sequence))

        names = list(message.joint_names)
        positions = list(message.position)
        velocities = list(message.velocity)

        if not (
            bool(message.joint_state_valid)
            and bool(message.imu_valid)
            and bool(message.synchronized)
        ):
            self.invalid_inputs += 1

        if not (
            len(names) == 25
            and len(set(names)) == 25
            and len(positions) == 25
            and len(velocities) == 25
        ):
            self.bad_input_dimensions += 1

        values = positions + velocities + [
            float(message.pelvis_orientation.x),
            float(message.pelvis_orientation.y),
            float(message.pelvis_orientation.z),
            float(message.pelvis_orientation.w),
            float(message.pelvis_angular_velocity.x),
            float(message.pelvis_angular_velocity.y),
            float(message.pelvis_angular_velocity.z),
            float(message.pelvis_linear_acceleration.x),
            float(message.pelvis_linear_acceleration.y),
            float(message.pelvis_linear_acceleration.z),
        ]

        if not all(math.isfinite(float(value)) for value in values):
            self.nonfinite_inputs += 1

    def _output_callback(self, message: ContactState) -> None:
        self.output_arrivals.append(time.monotonic())
        self.output_sequences.append(int(message.sequence))
        self.output_source_stamps.append(stamp_to_ns(message.source_stamp))

        support_mode = int(message.support_mode)
        self.support_modes[support_mode] += 1
        self.status_messages[str(message.status_message)] += 1

        values = [
            float(message.source_age_sec),
            float(message.support_state_age_sec),
            float(message.left_contact_confidence),
            float(message.right_contact_confidence),
            float(message.left_leg_speed),
            float(message.right_leg_speed),
            float(message.pelvis_roll),
            float(message.pelvis_pitch),
        ]
        if not all(math.isfinite(value) for value in values):
            self.invalid_output_values += 1

        if bool(message.estimate_valid):
            self.valid_output_count += 1

        if (
            support_mode == 3
            and bool(message.left_contact)
            and bool(message.right_contact)
            and bool(message.synchronized_inputs)
            and bool(message.estimate_valid)
            and int(message.evidence_mode) == 1
            and str(message.status_message) == "OK_DOUBLE_SUPPORT"
        ):
            self.double_support_count += 1

    def _diagnostic_callback(self, message: DiagnosticArray) -> None:
        for status in message.status:
            if (
                status.hardware_id == "contact_state_builder"
                or status.name.endswith("contact_state_builder")
            ):
                self.diagnostic_messages += 1
                values = {
                    str(item.key): str(item.value)
                    for item in status.values
                }
                self.latest_diagnostic = values
                model_error = values.get("model_error", "").strip()
                if model_error:
                    self.model_errors[model_error] += 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit Layer 03-04.29 contact runtime"
    )
    parser.add_argument("--duration", type=float, default=8.0)
    parser.add_argument(
        "--input",
        default="/humanoid/state/synchronized",
    )
    parser.add_argument(
        "--output",
        default="/humanoid/state/contact",
    )
    parser.add_argument(
        "--minimum-input-messages",
        type=int,
        default=100,
    )
    parser.add_argument(
        "--minimum-output-messages",
        type=int,
        default=30,
    )
    parser.add_argument(
        "--minimum-valid-outputs",
        type=int,
        default=1,
    )
    parser.add_argument(
        "--require-double-support",
        action="store_true",
    )
    parser.add_argument(
        "--minimum-double-support-messages",
        type=int,
        default=20,
    )
    parser.add_argument(
        "--evidence",
        type=Path,
        default=None,
    )
    args = parser.parse_args()

    if not math.isfinite(args.duration) or args.duration <= 0.0:
        print("FAIL: duration must be positive and finite")
        return 2

    rclpy.init()
    node = RuntimeAuditNode(args.input, args.output)

    try:
        deadline = time.monotonic() + args.duration
        while time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.02)
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

    nonzero_output_stamps = [
        value for value in node.output_source_stamps if value > 0
    ]

    observed_input_stamp_set = set(node.input_stamps)
    # DDS subscriptions can begin receiving at different times. Compare
    # source stamps only within the input observer's recorded time window.
    first_input_stamp = min(observed_input_stamp_set, default=0)
    last_input_stamp = max(observed_input_stamp_set, default=0)
    comparable_output_stamps = [
        stamp for stamp in nonzero_output_stamps
        if first_input_stamp <= stamp <= last_input_stamp
    ]
    matching_output_stamps = sum(
        stamp in observed_input_stamp_set for stamp in comparable_output_stamps
    )
    stamp_match_ratio = (
        matching_output_stamps / len(comparable_output_stamps)
        if comparable_output_stamps
        else 0.0
    )

    checks: list[tuple[str, bool, str]] = [
        (
            "INPUT_MESSAGE_COUNT",
            len(node.input_stamps) >= args.minimum_input_messages,
            f"count={len(node.input_stamps)}",
        ),
        (
            "INPUT_VALIDITY",
            node.invalid_inputs == 0,
            f"invalid={node.invalid_inputs}",
        ),
        (
            "INPUT_DIMENSIONS",
            node.bad_input_dimensions == 0,
            f"bad_dimensions={node.bad_input_dimensions}",
        ),
        (
            "INPUT_FINITE",
            node.nonfinite_inputs == 0,
            f"nonfinite={node.nonfinite_inputs}",
        ),
        (
            "INPUT_STAMPS_NONDECREASING",
            nondecreasing(node.input_stamps),
            f"repeated={repeated_count(node.input_stamps)}",
        ),
        (
            "INPUT_SEQUENCE_STRICTLY_INCREASING",
            strictly_increasing(node.input_sequences),
            (
                f"first={node.input_sequences[0] if node.input_sequences else 'none'} "
                f"last={node.input_sequences[-1] if node.input_sequences else 'none'}"
            ),
        ),
        (
            "OUTPUT_MESSAGE_COUNT",
            len(node.output_sequences) >= args.minimum_output_messages,
            f"count={len(node.output_sequences)}",
        ),
        (
            "OUTPUT_SEQUENCE_STRICTLY_INCREASING",
            strictly_increasing(node.output_sequences),
            (
                f"first={node.output_sequences[0] if node.output_sequences else 'none'} "
                f"last={node.output_sequences[-1] if node.output_sequences else 'none'}"
            ),
        ),
        (
            "OUTPUT_SOURCE_STAMPS_NONDECREASING",
            nondecreasing(nonzero_output_stamps),
            f"repeated={repeated_count(nonzero_output_stamps)}",
        ),
        (
            "OUTPUT_VALUES_FINITE",
            node.invalid_output_values == 0,
            f"invalid={node.invalid_output_values}",
        ),
        (
            "OUTPUT_SOURCE_STAMP_MATCH",
            len(comparable_output_stamps) >= args.minimum_output_messages
            and stamp_match_ratio >= 0.90,
            (
                f"ratio={stamp_match_ratio:.6f}, "
                f"compared={len(comparable_output_stamps)}, "
                f"outside_input_window={len(nonzero_output_stamps) - len(comparable_output_stamps)}"
            ),
        ),
        (
            "VALID_CONTACT_OUTPUTS",
            node.valid_output_count >= args.minimum_valid_outputs,
            f"count={node.valid_output_count}",
        ),
        (
            "DIAGNOSTIC_RECEIVED",
            node.diagnostic_messages >= 1,
            f"count={node.diagnostic_messages}",
        ),
        (
            "MODEL_VALID",
            node.latest_diagnostic.get("model_valid") == "True",
            f"value={node.latest_diagnostic.get('model_valid', 'missing')}",
        ),
        (
            "MODEL_ERROR_EMPTY",
            node.latest_diagnostic.get("model_error", "") == "",
            (
                "latest="
                + repr(node.latest_diagnostic.get("model_error", "missing"))
                + "; observed="
                + (
                    "none"
                    if not node.model_errors
                    else json.dumps(dict(node.model_errors), sort_keys=True)
                )
            ),
        ),
    ]

    if args.require_double_support:
        checks.append(
            (
                "STABLE_DOUBLE_SUPPORT",
                (
                    node.double_support_count
                    >= args.minimum_double_support_messages
                ),
                f"count={node.double_support_count}",
            )
        )

    failed = False
    for name, passed, details in checks:
        print(f"{'PASS' if passed else 'FAIL'}: {name}: {details}")
        if not passed:
            failed = True

    evidence = {
        "duration_sec": args.duration,
        "input_topic": args.input,
        "output_topic": args.output,
        "input_message_count": len(node.input_stamps),
        "input_frequency_hz": frequency_hz(node.input_arrivals),
        "invalid_input_count": node.invalid_inputs,
        "bad_input_dimension_count": node.bad_input_dimensions,
        "nonfinite_input_count": node.nonfinite_inputs,
        "input_repeated_stamp_count": repeated_count(node.input_stamps),
        "output_message_count": len(node.output_sequences),
        "output_frequency_hz": frequency_hz(node.output_arrivals),
        "output_repeated_source_stamp_count": repeated_count(
            nonzero_output_stamps
        ),
        "output_source_stamp_match_ratio": stamp_match_ratio,
        "comparable_output_source_stamp_count": len(comparable_output_stamps),
        "valid_contact_output_count": node.valid_output_count,
        "double_support_count": node.double_support_count,
        "support_modes": dict(sorted(node.support_modes.items())),
        "status_messages": dict(sorted(node.status_messages.items())),
        "diagnostic_message_count": node.diagnostic_messages,
        "latest_diagnostic": node.latest_diagnostic,
        "model_errors": dict(sorted(node.model_errors.items())),
        "require_double_support": args.require_double_support,
        "result": "FAIL" if failed else "PASS",
    }

    if args.evidence is not None:
        args.evidence.parent.mkdir(parents=True, exist_ok=True)
        args.evidence.write_text(
            json.dumps(evidence, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    print(
        "LAYER 03-04.29 RUNTIME AUDIT RESULT: "
        + ("FAIL" if failed else "PASS")
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
