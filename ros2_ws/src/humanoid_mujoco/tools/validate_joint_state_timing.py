#!/usr/bin/env python3

import math
import statistics
import sys
import time

import rclpy
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from sensor_msgs.msg import JointState


TARGET_FREQUENCY_HZ = 250.0
TARGET_PERIOD_SEC = 1.0 / TARGET_FREQUENCY_HZ

# About 5 seconds of data at 250 Hz.
TARGET_MESSAGE_COUNT = 1250
ACQUISITION_TIMEOUT_SEC = 15.0

# Deliberately non-strict frequency acceptance.
MIN_ACCEPTABLE_FREQUENCY_HZ = 225.0
MAX_ACCEPTABLE_FREQUENCY_HZ = 275.0

# Corresponding relaxed mean-period acceptance.
MIN_ACCEPTABLE_MEAN_PERIOD_SEC = 0.00364
MAX_ACCEPTABLE_MEAN_PERIOD_SEC = 0.00445

# Permit occasional scheduling jitter without allowing
# sustained timing degradation.
MAX_ACCEPTABLE_P99_PERIOD_SEC = 0.008
MAX_ACCEPTABLE_STAMP_GAP_SEC = 0.020

EXPECTED_JOINT_COUNT = 25


def stamp_to_seconds(stamp):
    return (
        float(stamp.sec)
        +
        float(stamp.nanosec) * 1.0e-9
    )


def percentile(values, percentile_value):
    if not values:
        return float("nan")

    ordered = sorted(values)

    if len(ordered) == 1:
        return ordered[0]

    position = (
        (len(ordered) - 1)
        * percentile_value
        / 100.0
    )

    lower = math.floor(position)
    upper = math.ceil(position)

    if lower == upper:
        return ordered[int(position)]

    fraction = position - lower

    return (
        ordered[lower] * (1.0 - fraction)
        +
        ordered[upper] * fraction
    )


class JointStateTimingValidator(Node):

    def __init__(self):
        super().__init__(
            "layer_05_02_04_joint_state_timing_validator"
        )

        qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=1000,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.header_times = []
        self.arrival_times = []

        self.bad_joint_count = 0
        self.bad_array_length = 0
        self.nonfinite_state_count = 0

        self.subscription = self.create_subscription(
            JointState,
            "/joint_states",
            self._callback,
            qos,
        )

    def _callback(self, msg):
        arrival_time = time.monotonic_ns() * 1.0e-9
        header_time = stamp_to_seconds(msg.header.stamp)

        if not math.isfinite(header_time):
            return

        if len(msg.name) != EXPECTED_JOINT_COUNT:
            self.bad_joint_count += 1

        if (
            len(msg.position) != len(msg.name)
            or len(msg.velocity) != len(msg.name)
            or len(msg.effort) != len(msg.name)
        ):
            self.bad_array_length += 1

        for values in (
            msg.position,
            msg.velocity,
            msg.effort,
        ):
            if any(
                not math.isfinite(float(value))
                for value in values
            ):
                self.nonfinite_state_count += 1
                break

        self.header_times.append(header_time)
        self.arrival_times.append(arrival_time)


def calculate_deltas(values):
    return [
        current - previous
        for previous, current in zip(
            values[:-1],
            values[1:],
        )
    ]


def main():
    print("=" * 72)
    print(
        "LAYER 05-02.04 — JOINT STATE TIMING VALIDATION"
    )
    print("=" * 72)

    print(
        f"Target frequency:              "
        f"{TARGET_FREQUENCY_HZ:.3f} Hz"
    )

    print(
        f"Target period:                 "
        f"{TARGET_PERIOD_SEC * 1000.0:.3f} ms"
    )

    print(
        f"Required fresh messages:       "
        f"{TARGET_MESSAGE_COUNT}"
    )

    print(
        f"Acceptable mean frequency:    "
        f"{MIN_ACCEPTABLE_FREQUENCY_HZ:.1f}–"
        f"{MAX_ACCEPTABLE_FREQUENCY_HZ:.1f} Hz"
    )

    print(
        f"Acceptable mean period:       "
        f"{MIN_ACCEPTABLE_MEAN_PERIOD_SEC * 1000.0:.3f}–"
        f"{MAX_ACCEPTABLE_MEAN_PERIOD_SEC * 1000.0:.3f} ms"
    )

    print("-" * 72)

    rclpy.init()

    node = JointStateTimingValidator()

    start_wall = time.monotonic()

    try:
        while (
            len(node.header_times)
            < TARGET_MESSAGE_COUNT
        ):
            if (
                time.monotonic() - start_wall
                > ACQUISITION_TIMEOUT_SEC
            ):
                break

            rclpy.spin_once(
                node,
                timeout_sec=0.05,
            )

    finally:
        node.destroy_node()
        rclpy.shutdown()

    count = len(node.header_times)

    print(
        f"Fresh messages received:       "
        f"{count}"
    )

    errors = []
    warnings = []

    if count < TARGET_MESSAGE_COUNT:
        errors.append(
            f"Only {count} fresh messages received; "
            f"expected at least {TARGET_MESSAGE_COUNT}"
        )

    if count < 2:
        errors.append(
            "Insufficient messages for timing analysis"
        )

        print("-" * 72)
        print("RESULT: FAIL")

        for error in errors:
            print(f"  FAIL: {error}")

        print("=" * 72)

        return 1

    header_deltas = calculate_deltas(
        node.header_times
    )

    arrival_deltas = calculate_deltas(
        node.arrival_times
    )

    backward_count = sum(
        delta < 0.0
        for delta in header_deltas
    )

    duplicate_count = sum(
        delta == 0.0
        for delta in header_deltas
    )

    positive_header_deltas = [
        delta
        for delta in header_deltas
        if delta > 0.0
    ]

    if not positive_header_deltas:
        errors.append(
            "No positive timestamp intervals detected"
        )

        print("-" * 72)
        print("RESULT: FAIL")

        for error in errors:
            print(f"  FAIL: {error}")

        print("=" * 72)

        return 1

    mean_period = statistics.mean(
        positive_header_deltas
    )

    median_period = statistics.median(
        positive_header_deltas
    )

    minimum_period = min(
        positive_header_deltas
    )

    maximum_period = max(
        positive_header_deltas
    )

    p95_period = percentile(
        positive_header_deltas,
        95.0,
    )

    p99_period = percentile(
        positive_header_deltas,
        99.0,
    )

    period_stddev = (
        statistics.pstdev(
            positive_header_deltas
        )
        if len(positive_header_deltas) > 1
        else 0.0
    )

    mean_frequency = (
        1.0 / mean_period
        if mean_period > 0.0
        else float("inf")
    )

    period_errors = [
        delta - TARGET_PERIOD_SEC
        for delta in positive_header_deltas
    ]

    rms_period_error = math.sqrt(
        statistics.mean(
            error * error
            for error in period_errors
        )
    )

    p99_limit_gap_count = sum(
        delta > MAX_ACCEPTABLE_P99_PERIOD_SEC
        for delta in positive_header_deltas
    )

    max_gap_limit_count = sum(
        delta > MAX_ACCEPTABLE_STAMP_GAP_SEC
        for delta in positive_header_deltas
    )

    print()
    print("HEADER TIMESTAMP ANALYSIS")
    print("-" * 72)

    print(
        f"Backward timestamps:           "
        f"{backward_count}"
    )

    print(
        f"Duplicate timestamps:          "
        f"{duplicate_count}"
    )

    print(
        f"Mean timestamp frequency:      "
        f"{mean_frequency:.3f} Hz"
    )

    print(
        f"Mean timestamp period:         "
        f"{mean_period * 1000.0:.6f} ms"
    )

    print(
        f"Median timestamp period:       "
        f"{median_period * 1000.0:.6f} ms"
    )

    print(
        f"Minimum timestamp period:      "
        f"{minimum_period * 1000.0:.6f} ms"
    )

    print(
        f"Maximum timestamp period:      "
        f"{maximum_period * 1000.0:.6f} ms"
    )

    print(
        f"P95 timestamp period:          "
        f"{p95_period * 1000.0:.6f} ms"
    )

    print(
        f"P99 timestamp period:          "
        f"{p99_period * 1000.0:.6f} ms"
    )

    print(
        f"Timestamp period stddev:       "
        f"{period_stddev * 1000.0:.6f} ms"
    )

    print(
        f"RMS error from target period: "
        f"{rms_period_error * 1000.0:.6f} ms"
    )

    print(
        f"Timestamp gaps > P99 limit "
        f"({MAX_ACCEPTABLE_P99_PERIOD_SEC * 1000.0:.1f} ms): "
        f"{p99_limit_gap_count}"
    )

    print(
        f"Timestamp gaps > max limit "
        f"({MAX_ACCEPTABLE_STAMP_GAP_SEC * 1000.0:.1f} ms): "
        f"{max_gap_limit_count}"
    )

    if backward_count != 0:
        errors.append(
            f"{backward_count} backward timestamp events"
        )

    if duplicate_count != 0:
        errors.append(
            f"{duplicate_count} duplicate timestamp events"
        )

    if not (
        MIN_ACCEPTABLE_FREQUENCY_HZ
        <= mean_frequency
        <= MAX_ACCEPTABLE_FREQUENCY_HZ
    ):
        errors.append(
            "Mean timestamp frequency outside "
            f"{MIN_ACCEPTABLE_FREQUENCY_HZ:.1f}–"
            f"{MAX_ACCEPTABLE_FREQUENCY_HZ:.1f} Hz: "
            f"{mean_frequency:.3f} Hz"
        )

    if not (
        MIN_ACCEPTABLE_MEAN_PERIOD_SEC
        <= mean_period
        <= MAX_ACCEPTABLE_MEAN_PERIOD_SEC
    ):
        errors.append(
            "Mean timestamp period outside "
            f"{MIN_ACCEPTABLE_MEAN_PERIOD_SEC * 1000.0:.3f}–"
            f"{MAX_ACCEPTABLE_MEAN_PERIOD_SEC * 1000.0:.3f} ms: "
            f"{mean_period * 1000.0:.6f} ms"
        )

    if (
        p99_period
        > MAX_ACCEPTABLE_P99_PERIOD_SEC
    ):
        errors.append(
            f"P99 timestamp period exceeds "
            f"{MAX_ACCEPTABLE_P99_PERIOD_SEC * 1000.0:.1f} ms: "
            f"{p99_period * 1000.0:.6f} ms"
        )

    if (
        maximum_period
        > MAX_ACCEPTABLE_STAMP_GAP_SEC
    ):
        errors.append(
            f"Maximum timestamp gap exceeds "
            f"{MAX_ACCEPTABLE_STAMP_GAP_SEC * 1000.0:.1f} ms: "
            f"{maximum_period * 1000.0:.6f} ms"
        )

    if node.bad_joint_count != 0:
        errors.append(
            "Joint count changed during timing test: "
            f"{node.bad_joint_count} messages"
        )

    if node.bad_array_length != 0:
        errors.append(
            "JointState array-length mismatch detected: "
            f"{node.bad_array_length} messages"
        )

    if node.nonfinite_state_count != 0:
        errors.append(
            "Non-finite joint state detected: "
            f"{node.nonfinite_state_count} messages"
        )

    if arrival_deltas:
        arrival_mean = statistics.mean(
            arrival_deltas
        )

        arrival_minimum = min(
            arrival_deltas
        )

        arrival_maximum = max(
            arrival_deltas
        )

        arrival_p95 = percentile(
            arrival_deltas,
            95.0,
        )

        arrival_p99 = percentile(
            arrival_deltas,
            99.0,
        )

        arrival_stddev = (
            statistics.pstdev(
                arrival_deltas
            )
            if len(arrival_deltas) > 1
            else 0.0
        )

        print()
        print("HOST / DDS ARRIVAL ANALYSIS")
        print("-" * 72)

        print(
            f"Mean arrival interval:         "
            f"{arrival_mean * 1000.0:.6f} ms"
        )

        print(
            f"Minimum arrival interval:      "
            f"{arrival_minimum * 1000.0:.6f} ms"
        )

        print(
            f"Maximum arrival interval:      "
            f"{arrival_maximum * 1000.0:.6f} ms"
        )

        print(
            f"P95 arrival interval:          "
            f"{arrival_p95 * 1000.0:.6f} ms"
        )

        print(
            f"P99 arrival interval:          "
            f"{arrival_p99 * 1000.0:.6f} ms"
        )

        print(
            f"Arrival interval stddev:       "
            f"{arrival_stddev * 1000.0:.6f} ms"
        )

        if arrival_maximum > 0.050:
            warnings.append(
                "Host callback gap exceeded 50 ms; "
                "timestamp timing may still be valid"
            )

    print()
    print("STRUCTURAL CONTINUITY")
    print("-" * 72)

    print(
        f"Wrong joint-count messages:    "
        f"{node.bad_joint_count}"
    )

    print(
        f"Array-length failures:         "
        f"{node.bad_array_length}"
    )

    print(
        f"Non-finite state messages:     "
        f"{node.nonfinite_state_count}"
    )

    print()
    print("=" * 72)

    if errors:
        print("RESULT: FAIL")

        for error in errors:
            print(f"  FAIL: {error}")

        if warnings:
            for warning in warnings:
                print(f"  WARN: {warning}")

        print("=" * 72)

        return 1

    print("FRESH MESSAGE COUNT:                    PASS")
    print("STRICT TIMESTAMP MONOTONICITY:          PASS")
    print("DUPLICATE TIMESTAMP CHECK:              PASS")
    print(
        f"{TARGET_FREQUENCY_HZ:.0f} HZ MEAN FREQUENCY:                  PASS"
    )
    print(
        f"{TARGET_PERIOD_SEC * 1000.0:.0f} MS MEAN PERIOD:                       PASS"
    )
    print("P99 PERIOD LIMIT:                       PASS")
    print("MAXIMUM TIMESTAMP GAP:                  PASS")
    print("25-JOINT CONTINUITY:                    PASS")
    print("ARRAY-LENGTH CONTINUITY:                PASS")
    print("FINITE STATE CONTINUITY:                PASS")

    if warnings:
        for warning in warnings:
            print(f"WARN: {warning}")

    print("RESULT: PASS")
    print("=" * 72)

    return 0


if __name__ == "__main__":
    sys.exit(main())

