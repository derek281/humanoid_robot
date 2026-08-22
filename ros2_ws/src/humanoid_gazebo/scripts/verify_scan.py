#!/usr/bin/env python3

import math
import statistics
import sys
import time
from typing import List, Optional, Tuple

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan

SCAN_TOPIC = "/scan"

EXPECTED_FRAME = "lidar_link"
EXPECTED_SAMPLE_COUNT = 720
EXPECTED_RANGE_MIN = 0.12
EXPECTED_RANGE_MAX = 12.0
EXPECTED_RATE_HZ = 10.0

MINIMUM_ACCEPTABLE_RATE_HZ = 7.0
MAXIMUM_ACCEPTABLE_RATE_HZ = 13.0

MESSAGE_TARGET = 20
MESSAGE_TIMEOUT_SECONDS = 15.0

class ScanVerifier(Node):
    """Receive and store LaserScan messages for validation."""

    def __init__(self) -> None:
        super().__init__("scan_verifier")

        self.messages: List[LaserScan] = []
        self.receive_times: List[float] = []

        self.subscription = self.create_subscription(
            LaserScan,
            SCAN_TOPIC,
            self.scan_callback,
            qos_profile_sensor_data,
        )

        self.get_logger().info(
            f"Waiting for {MESSAGE_TARGET} messages from {SCAN_TOPIC}"
        )

    def scan_callback(self, message: LaserScan) -> None:
        """Store one LaserScan message and its local receive time."""

        self.messages.append(message)
        self.receive_times.append(time.monotonic())

        message_count = len(self.messages)

        if message_count == 1:
            self.get_logger().info(
                "Received the first LaserScan message."
            )

        if message_count == MESSAGE_TARGET:
            self.get_logger().info(
                f"Received {message_count} LaserScan messages."
            )

def stamp_to_nanoseconds(message: LaserScan) -> int:
    """Convert the message header timestamp to nanoseconds."""

    seconds = int(message.header.stamp.sec)
    nanoseconds = int(message.header.stamp.nanosec)

    return seconds * 1_000_000_000 + nanoseconds

def calculate_rate_from_receive_times(
    receive_times: List[float],
) -> Optional[float]:
    """Calculate message frequency using local monotonic time."""

    if len(receive_times) < 2:
        return None

    intervals = []

    for previous_time, current_time in zip(
        receive_times[:-1],
        receive_times[1:],
    ):
        interval = current_time - previous_time

        if interval > 0.0:
            intervals.append(interval)

    if not intervals:
        return None

    average_interval = statistics.mean(intervals)

    if average_interval <= 0.0:
        return None

    return 1.0 / average_interval

def calculate_rate_from_header_stamps(
    messages: List[LaserScan],
) -> Optional[float]:
    """Calculate simulation frequency using ROS header timestamps."""

    if len(messages) < 2:
        return None

    first_stamp = stamp_to_nanoseconds(messages[0])
    last_stamp = stamp_to_nanoseconds(messages[-1])

    elapsed_nanoseconds = last_stamp - first_stamp

    if elapsed_nanoseconds <= 0:
        return None

    interval_count = len(messages) - 1
    elapsed_seconds = elapsed_nanoseconds / 1_000_000_000.0

    if elapsed_seconds <= 0.0:
        return None

    return interval_count / elapsed_seconds

def calculate_header_interval(
    messages: List[LaserScan],
) -> Optional[float]:
    """Calculate average interval between message timestamps."""

    rate = calculate_rate_from_header_stamps(messages)

    if rate is None or rate <= 0.0:
        return None

    return 1.0 / rate

def print_check(
    description: str,
    passed: bool,
    actual: object,
    expected: object,
) -> bool:
    """Print one required validation result."""

    status = "PASS" if passed else "FAIL"

    print(
        f"[{status}] {description}\n"
        f"       Actual:   {actual}\n"
        f"       Expected: {expected}"
    )

    return passed

def print_information(
    description: str,
    actual: object,
    explanation: str,
) -> None:
    """Print a non-failing informational result."""

    print(
        f"[INFO] {description}\n"
        f"       Actual:      {actual}\n"
        f"       Explanation: {explanation}"
    )

def is_rate_acceptable(rate: Optional[float]) -> bool:
    """Return true when the measured rate is near 10 Hz."""

    if rate is None:
        return False

    return (
        MINIMUM_ACCEPTABLE_RATE_HZ
        <= rate
        <= MAXIMUM_ACCEPTABLE_RATE_HZ
    )

def analyze_scan(
    messages: List[LaserScan],
    receive_times: List[float],
) -> Tuple[bool, int]:
    """Analyze all received LaserScan messages."""

    first_scan = messages[0]
    last_scan = messages[-1]

    sample_count = len(last_scan.ranges)

    field_of_view_radians = (
        float(last_scan.angle_max)
        - float(last_scan.angle_min)
    )

    field_of_view_degrees = math.degrees(
        field_of_view_radians
    )

    receive_rate = calculate_rate_from_receive_times(
        receive_times
    )

    header_rate = calculate_rate_from_header_stamps(
        messages
    )

    header_interval = calculate_header_interval(
        messages
    )

    finite_ranges = [
        float(value)
        for value in last_scan.ranges
        if math.isfinite(value)
    ]

    infinite_ranges = [
        float(value)
        for value in last_scan.ranges
        if math.isinf(value)
    ]

    nan_ranges = [
        float(value)
        for value in last_scan.ranges
        if math.isnan(value)
    ]

    first_stamp = stamp_to_nanoseconds(first_scan)
    last_stamp = stamp_to_nanoseconds(last_scan)

    required_checks = [
        (
            "Frame ID",
            last_scan.header.frame_id == EXPECTED_FRAME,
            last_scan.header.frame_id,
            EXPECTED_FRAME,
        ),
        (
            "Sample count",
            sample_count == EXPECTED_SAMPLE_COUNT,
            sample_count,
            EXPECTED_SAMPLE_COUNT,
        ),
        (
            "Minimum angle",
            abs(float(last_scan.angle_min) + math.pi) < 0.05,
            f"{last_scan.angle_min:.9f} rad",
            "approximately -3.141593 rad",
        ),
        (
            "Maximum angle",
            abs(float(last_scan.angle_max) - math.pi) < 0.05,
            f"{last_scan.angle_max:.9f} rad",
            "approximately +3.141593 rad",
        ),
        (
            "360-degree field of view",
            abs(
                field_of_view_radians
                - (2.0 * math.pi)
            )
            < 0.10,
            f"{field_of_view_degrees:.3f} degrees",
            "approximately 360 degrees",
        ),
        (
            "Positive angle increment",
            float(last_scan.angle_increment) > 0.0,
            f"{last_scan.angle_increment:.9f} rad",
            "greater than zero",
        ),
        (
            "Minimum range",
            abs(
                float(last_scan.range_min)
                - EXPECTED_RANGE_MIN
            )
            < 0.02,
            f"{last_scan.range_min:.3f} m",
            f"{EXPECTED_RANGE_MIN:.2f} m",
        ),
        (
            "Maximum range",
            abs(
                float(last_scan.range_max)
                - EXPECTED_RANGE_MAX
            )
            < 0.10,
            f"{last_scan.range_max:.3f} m",
            f"{EXPECTED_RANGE_MAX:.1f} m",
        ),
        (
            "Timestamp is nonzero",
            last_stamp > 0,
            last_stamp,
            "greater than zero",
        ),
        (
            "Timestamp progresses",
            last_stamp > first_stamp,
            f"{first_stamp} -> {last_stamp}",
            "last timestamp greater than first timestamp",
        ),
        (
            "Header timestamp frequency",
            is_rate_acceptable(header_rate),
            (
                f"{header_rate:.3f} Hz"
                if header_rate is not None
                else "unavailable"
            ),
            f"approximately {EXPECTED_RATE_HZ:.1f} Hz",
        ),
        (
            "Local receive frequency",
            is_rate_acceptable(receive_rate),
            (
                f"{receive_rate:.3f} Hz"
                if receive_rate is not None
                else "unavailable"
            ),
            f"approximately {EXPECTED_RATE_HZ:.1f} Hz",
        ),
    ]

    print()
    print("=" * 72)
    print("ROS 2 LASERSCAN VERIFICATION")
    print("=" * 72)

    print(f"Topic:                    {SCAN_TOPIC}")
    print(f"Messages received:        {len(messages)}")
    print(f"Frame:                    {last_scan.header.frame_id}")
    print(f"Samples:                  {sample_count}")
    print(
        f"Angle minimum:            "
        f"{last_scan.angle_min:.9f} rad"
    )
    print(
        f"Angle maximum:            "
        f"{last_scan.angle_max:.9f} rad"
    )
    print(
        f"Angle increment:          "
        f"{last_scan.angle_increment:.9f} rad"
    )
    print(
        f"Field of view:            "
        f"{field_of_view_radians:.9f} rad"
    )
    print(
        f"Field of view:            "
        f"{field_of_view_degrees:.3f} degrees"
    )
    print(
        f"Range minimum:            "
        f"{last_scan.range_min:.3f} m"
    )
    print(
        f"Range maximum:            "
        f"{last_scan.range_max:.3f} m"
    )
    print(
        f"Message scan_time field:  "
        f"{last_scan.scan_time:.6f} s"
    )

    if header_interval is not None:
        print(
            f"Measured header interval: "
            f"{header_interval:.6f} s"
        )
    else:
        print(
            "Measured header interval: unavailable"
        )

    if header_rate is not None:
        print(
            f"Header timestamp rate:    "
            f"{header_rate:.3f} Hz"
        )
    else:
        print(
            "Header timestamp rate:    unavailable"
        )

    if receive_rate is not None:
        print(
            f"Local receive rate:       "
            f"{receive_rate:.3f} Hz"
        )
    else:
        print(
            "Local receive rate:       unavailable"
        )

    print(f"Finite ranges:            {len(finite_ranges)}")
    print(f"Infinite ranges:          {len(infinite_ranges)}")
    print(f"NaN ranges:               {len(nan_ranges)}")

    print()

    all_required_checks_passed = True
    failed_checks = 0

    for description, passed, actual, expected in required_checks:
        result = print_check(
            description,
            passed,
            actual,
            expected,
        )

        if not result:
            all_required_checks_passed = False
            failed_checks += 1

    print()

    if float(last_scan.scan_time) > 0.0:
        scan_time_passed = (
            0.05
            <= float(last_scan.scan_time)
            <= 0.20
        )

        print_check(
            "Published scan_time field",
            scan_time_passed,
            f"{last_scan.scan_time:.6f} s",
            "approximately 0.10 s",
        )

        if not scan_time_passed:
            print_information(
                "Published scan_time is outside the expected range",
                f"{last_scan.scan_time:.6f} s",
                (
                    "The actual scan frequency is validated "
                    "separately from header timestamps and local "
                    "receive timing."
                ),
            )
    else:
        print_information(
            "Published scan_time field is not populated",
            f"{last_scan.scan_time:.6f} s",
            (
                "This Gazebo LaserScan publisher leaves scan_time "
                "at zero. The real scan interval is validated using "
                "successive header timestamps and receive timing."
            ),
        )

    print()
    print("=" * 72)

    if finite_ranges:
        nearest_range = min(finite_ranges)
        farthest_finite_range = max(finite_ranges)

        print(
            "[INFO] Nearest finite obstacle: "
            f"{nearest_range:.3f} m"
        )

        print(
            "[INFO] Farthest finite return: "
            f"{farthest_finite_range:.3f} m"
        )
    else:
        print(
            "[WARNING] No finite obstacle ranges were received."
        )

        print(
            "[WARNING] The LiDAR may have no collision geometry "
            "inside its maximum range."
        )

    if infinite_ranges:
        print(
            "[INFO] Infinite ranges indicate directions with no "
            "obstacle inside the configured maximum range."
        )

    if nan_ranges:
        print(
            "[WARNING] NaN range measurements were detected."
        )
    else:
        print(
            "[INFO] No NaN range measurements were detected."
        )

    print("=" * 72)

    return all_required_checks_passed, failed_checks

def main() -> int:
    """Run the LaserScan verification node."""

    rclpy.init()

    node = ScanVerifier()

    deadline = (
        time.monotonic()
        + MESSAGE_TIMEOUT_SECONDS
    )

    try:
        while (
            rclpy.ok()
            and len(node.messages) < MESSAGE_TARGET
            and time.monotonic() < deadline
        ):
            rclpy.spin_once(
                node,
                timeout_sec=0.50,
            )

        if not node.messages:
            print()
            print(
                "[FAIL] No LaserScan messages were received."
            )
            print(f"       Topic: {SCAN_TOPIC}")
            print(
                "       Confirm that Gazebo is running and "
                "that /scan has one publisher."
            )

            return 1

        if len(node.messages) < 2:
            print()
            print(
                "[FAIL] Only one LaserScan message was received."
            )
            print(
                "       Frequency and timestamp progression "
                "cannot be verified."
            )

            return 1

        passed, failed_checks = analyze_scan(
            node.messages,
            node.receive_times,
        )

        print()

        if passed:
            print(
                "Layer 06-08.64 result: "
                "all required /scan checks passed."
            )

            return 0

        print(
            "Layer 06-08.64 result: "
            f"{failed_checks} required check(s) failed."
        )

        return 1

    except KeyboardInterrupt:
        print()
        print(
            "Verification interrupted by the user."
        )

        return 130

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

if __name__ == "__main__":
    sys.exit(main())
