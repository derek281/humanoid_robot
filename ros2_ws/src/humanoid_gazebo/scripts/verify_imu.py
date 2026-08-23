#!/usr/bin/env python3

from __future__ import annotations

import math
import statistics
import sys
import time
from typing import List, Optional, Sequence, Tuple

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu

IMU_TOPIC = "/imu/data"
EXPECTED_FRAME = "imu_link"

EXPECTED_RATE_HZ = 100.0
MINIMUM_HEADER_RATE_HZ = 80.0
MAXIMUM_HEADER_RATE_HZ = 120.0

MINIMUM_GRAVITY_MAGNITUDE = 8.0
MAXIMUM_GRAVITY_MAGNITUDE = 11.5

MAXIMUM_STATIONARY_ANGULAR_SPEED = 0.10

MESSAGE_TARGET = 100
MESSAGE_TIMEOUT_SECONDS = 20.0

class ImuVerifier(Node):
    """Receive simulated IMU messages for validation."""

    def __init__(self) -> None:
        super().__init__("imu_verifier")

        self.messages: List[Imu] = []
        self.receive_times: List[float] = []

        self.subscription = self.create_subscription(
            Imu,
            IMU_TOPIC,
            self.imu_callback,
            qos_profile_sensor_data,
        )

        self.get_logger().info(
            f"Waiting for {MESSAGE_TARGET} messages from "
            f"{IMU_TOPIC}"
        )

    def imu_callback(self, message: Imu) -> None:
        """Store one IMU message and its local receive time."""

        self.messages.append(message)
        self.receive_times.append(time.monotonic())

        message_count = len(self.messages)

        if message_count == 1:
            self.get_logger().info(
                "Received the first IMU message."
            )

        if message_count == MESSAGE_TARGET:
            self.get_logger().info(
                f"Received {message_count} IMU messages."
            )

def stamp_to_nanoseconds(message: Imu) -> int:
    """Convert the ROS timestamp to integer nanoseconds."""

    seconds = int(message.header.stamp.sec)
    nanoseconds = int(message.header.stamp.nanosec)

    return seconds * 1_000_000_000 + nanoseconds

def calculate_header_rate(
    messages: Sequence[Imu],
) -> Optional[float]:
    """Calculate rate from ROS message timestamps."""

    if len(messages) < 2:
        return None

    first_stamp = stamp_to_nanoseconds(messages[0])
    last_stamp = stamp_to_nanoseconds(messages[-1])

    elapsed_nanoseconds = last_stamp - first_stamp

    if elapsed_nanoseconds <= 0:
        return None

    elapsed_seconds = elapsed_nanoseconds / 1_000_000_000.0
    interval_count = len(messages) - 1

    if elapsed_seconds <= 0.0:
        return None

    return interval_count / elapsed_seconds

def calculate_receive_rate(
    receive_times: Sequence[float],
) -> Optional[float]:
    """Calculate rate from local monotonic receive times."""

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

def is_finite(value: float) -> bool:
    """Return true when a floating-point value is finite."""

    return math.isfinite(float(value))

def all_finite(values: Sequence[float]) -> bool:
    """Return true when every value is finite."""

    return all(is_finite(value) for value in values)

def vector_magnitude(
    x_value: float,
    y_value: float,
    z_value: float,
) -> float:
    """Calculate the magnitude of a three-dimensional vector."""

    return math.sqrt(
        float(x_value) ** 2
        + float(y_value) ** 2
        + float(z_value) ** 2
    )

def quaternion_magnitude(message: Imu) -> float:
    """Calculate the orientation quaternion magnitude."""

    orientation = message.orientation

    return math.sqrt(
        float(orientation.x) ** 2
        + float(orientation.y) ** 2
        + float(orientation.z) ** 2
        + float(orientation.w) ** 2
    )

def covariance_diagonal(
    covariance: Sequence[float],
) -> Tuple[float, float, float]:
    """Return the X, Y and Z covariance diagonal values."""

    return (
        float(covariance[0]),
        float(covariance[4]),
        float(covariance[8]),
    )

def covariance_is_valid(
    covariance: Sequence[float],
) -> bool:
    """Validate a ROS 3x3 covariance array."""

    if len(covariance) != 9:
        return False

    if not all_finite(covariance):
        return False

    diagonal = covariance_diagonal(covariance)

    if covariance[0] == -1.0:
        return True

    return all(value >= 0.0 for value in diagonal)

def print_check(
    description: str,
    passed: bool,
    actual: object,
    expected: object,
) -> bool:
    """Print one required verification result."""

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

def analyze_messages(
    messages: Sequence[Imu],
    receive_times: Sequence[float],
) -> Tuple[bool, int]:
    """Perform all simulated IMU verification checks."""

    first_message = messages[0]
    last_message = messages[-1]

    first_stamp = stamp_to_nanoseconds(first_message)
    last_stamp = stamp_to_nanoseconds(last_message)

    header_rate = calculate_header_rate(messages)
    receive_rate = calculate_receive_rate(receive_times)

    quaternion_norm = quaternion_magnitude(last_message)

    angular_velocity = last_message.angular_velocity

    angular_speed = vector_magnitude(
        angular_velocity.x,
        angular_velocity.y,
        angular_velocity.z,
    )

    linear_acceleration = last_message.linear_acceleration

    acceleration_magnitude = vector_magnitude(
        linear_acceleration.x,
        linear_acceleration.y,
        linear_acceleration.z,
    )

    orientation_values = (
        float(last_message.orientation.x),
        float(last_message.orientation.y),
        float(last_message.orientation.z),
        float(last_message.orientation.w),
    )

    angular_velocity_values = (
        float(angular_velocity.x),
        float(angular_velocity.y),
        float(angular_velocity.z),
    )

    acceleration_values = (
        float(linear_acceleration.x),
        float(linear_acceleration.y),
        float(linear_acceleration.z),
    )

    orientation_covariance = list(
        last_message.orientation_covariance
    )

    angular_velocity_covariance = list(
        last_message.angular_velocity_covariance
    )

    acceleration_covariance = list(
        last_message.linear_acceleration_covariance
    )

    required_checks = [
        (
            "Frame ID",
            last_message.header.frame_id == EXPECTED_FRAME,
            last_message.header.frame_id,
            EXPECTED_FRAME,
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
            "Header timestamp rate",
            (
                header_rate is not None
                and MINIMUM_HEADER_RATE_HZ
                <= header_rate
                <= MAXIMUM_HEADER_RATE_HZ
            ),
            (
                f"{header_rate:.3f} Hz"
                if header_rate is not None
                else "unavailable"
            ),
            f"approximately {EXPECTED_RATE_HZ:.1f} Hz",
        ),
        (
            "Orientation values are finite",
            all_finite(orientation_values),
            orientation_values,
            "four finite quaternion values",
        ),
        (
            "Orientation quaternion is normalized",
            0.95 <= quaternion_norm <= 1.05,
            f"{quaternion_norm:.9f}",
            "approximately 1.0",
        ),
        (
            "Angular-velocity values are finite",
            all_finite(angular_velocity_values),
            angular_velocity_values,
            "three finite values",
        ),
        (
            "Stationary angular speed",
            angular_speed <= MAXIMUM_STATIONARY_ANGULAR_SPEED,
            f"{angular_speed:.9f} rad/s",
            (
                "less than or equal to "
                f"{MAXIMUM_STATIONARY_ANGULAR_SPEED:.2f} rad/s"
            ),
        ),
        (
            "Linear-acceleration values are finite",
            all_finite(acceleration_values),
            acceleration_values,
            "three finite values",
        ),
        (
            "Stationary acceleration magnitude",
            (
                MINIMUM_GRAVITY_MAGNITUDE
                <= acceleration_magnitude
                <= MAXIMUM_GRAVITY_MAGNITUDE
            ),
            f"{acceleration_magnitude:.6f} m/s^2",
            "approximately 9.81 m/s^2",
        ),
        (
            "Orientation covariance",
            covariance_is_valid(
                orientation_covariance
            ),
            orientation_covariance,
            "nine finite values with valid diagonal",
        ),
        (
            "Angular-velocity covariance",
            covariance_is_valid(
                angular_velocity_covariance
            ),
            angular_velocity_covariance,
            "nine finite values with valid diagonal",
        ),
        (
            "Linear-acceleration covariance",
            covariance_is_valid(
                acceleration_covariance
            ),
            acceleration_covariance,
            "nine finite values with valid diagonal",
        ),
    ]

    print()
    print("=" * 76)
    print("ROS 2 SIMULATED IMU VERIFICATION")
    print("=" * 76)

    print(f"Topic:                         {IMU_TOPIC}")
    print(f"Messages received:             {len(messages)}")
    print(f"Frame:                         {last_message.header.frame_id}")

    if header_rate is not None:
        print(
            f"Header timestamp rate:         "
            f"{header_rate:.3f} Hz"
        )
    else:
        print(
            "Header timestamp rate:         unavailable"
        )

    if receive_rate is not None:
        print(
            f"Local receive rate:            "
            f"{receive_rate:.3f} Hz"
        )
    else:
        print(
            "Local receive rate:            unavailable"
        )

    print(
        f"Orientation quaternion:        "
        f"[{orientation_values[0]:.6f}, "
        f"{orientation_values[1]:.6f}, "
        f"{orientation_values[2]:.6f}, "
        f"{orientation_values[3]:.6f}]"
    )

    print(
        f"Quaternion magnitude:          "
        f"{quaternion_norm:.9f}"
    )

    print(
        f"Angular velocity:              "
        f"[{angular_velocity_values[0]:.6f}, "
        f"{angular_velocity_values[1]:.6f}, "
        f"{angular_velocity_values[2]:.6f}] rad/s"
    )

    print(
        f"Angular-speed magnitude:       "
        f"{angular_speed:.9f} rad/s"
    )

    print(
        f"Linear acceleration:           "
        f"[{acceleration_values[0]:.6f}, "
        f"{acceleration_values[1]:.6f}, "
        f"{acceleration_values[2]:.6f}] m/s^2"
    )

    print(
        f"Acceleration magnitude:        "
        f"{acceleration_magnitude:.6f} m/s^2"
    )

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

    if receive_rate is not None:
        print_information(
            "Local wall-clock receive frequency",
            f"{receive_rate:.3f} Hz",
            (
                "This rate can be lower than 100 Hz when Gazebo "
                "runs below real time. The required configured-rate "
                "check uses ROS header timestamps."
            ),
        )

    if all(value == 0.0 for value in orientation_covariance):
        print_information(
            "Orientation covariance is all zeros",
            orientation_covariance,
            (
                "The Gazebo plugin may not calculate orientation "
                "uncertainty. This is not treated as an IMU "
                "publication failure."
            ),
        )

    dominant_acceleration_axis = max(
        (
            ("X", abs(acceleration_values[0])),
            ("Y", abs(acceleration_values[1])),
            ("Z", abs(acceleration_values[2])),
        ),
        key=lambda item: item[1],
    )

    print_information(
        "Dominant stationary acceleration axis",
        dominant_acceleration_axis[0],
        (
            "For an upright IMU aligned with the robot, gravity "
            "should normally dominate the Z axis."
        ),
    )

    print("=" * 76)

    return all_required_checks_passed, failed_checks

def main() -> int:
    """Run the simulated IMU verifier."""

    rclpy.init()

    node = ImuVerifier()

    deadline = time.monotonic() + MESSAGE_TIMEOUT_SECONDS

    try:
        while (
            rclpy.ok()
            and len(node.messages) < MESSAGE_TARGET
            and time.monotonic() < deadline
        ):
            rclpy.spin_once(
                node,
                timeout_sec=0.25,
            )

        if not node.messages:
            print()
            print("[FAIL] No IMU messages were received.")
            print(f"       Topic: {IMU_TOPIC}")
            print(
                "       Confirm that Gazebo is running and that "
                "/imu/data has one publisher."
            )

            return 1

        if len(node.messages) < 2:
            print()
            print("[FAIL] Only one IMU message was received.")
            print(
                "       Frequency and timestamp progression cannot "
                "be validated."
            )

            return 1

        passed, failed_checks = analyze_messages(
            node.messages,
            node.receive_times,
        )

        print()

        if passed:
            print(
                "Layer 06-08.67 result: "
                "all required /imu/data checks passed."
            )

            return 0

        print(
            "Layer 06-08.67 result: "
            f"{failed_checks} required check(s) failed."
        )

        return 1

    except KeyboardInterrupt:
        print()
        print("IMU verification interrupted by the user.")

        return 130

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

if __name__ == "__main__":
    sys.exit(main())
