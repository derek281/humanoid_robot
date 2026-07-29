#!/usr/bin/env python3

"""
Acceptance validator for Section 05-06.08.

The validator waits for calibrated PelvisImuState messages and checks:
- estimator node discovery;
- expected input subscription;
- no foot F/T subscription;
- READY calibration state;
- bias and estimate validity;
- finite output values;
- normalized quaternion;
- valid integration time;
- reasonable standing roll and pitch;
- sustained publication rate.

The script reports PASS or STOP conditions without closing the terminal.
"""

import math
import time
from typing import List, Optional

import rclpy
from humanoid_control_msgs.msg import PelvisImuState
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)


class PelvisImuEstimatorValidator(Node):
    """Collect and validate pelvis IMU estimator output."""

    def __init__(self) -> None:
        super().__init__('pelvis_imu_estimator_validator')

        qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=100,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.subscription = self.create_subscription(
            PelvisImuState,
            '/humanoid/state/pelvis_imu',
            self.message_callback,
            qos,
        )

        self.last_message: Optional[PelvisImuState] = None
        self.total_message_count = 0
        self.ready_message_count = 0

        self.first_ready_wall_time: Optional[float] = None
        self.last_ready_wall_time: Optional[float] = None

    def message_callback(
        self,
        message: PelvisImuState,
    ) -> None:
        """Record incoming messages and calibrated publication timing."""

        self.last_message = message
        self.total_message_count += 1

        if (
            message.calibration_state
            == PelvisImuState.CALIBRATION_READY
            and message.bias_valid
            and message.estimate_valid
        ):
            now = time.monotonic()

            if self.first_ready_wall_time is None:
                self.first_ready_wall_time = now

            self.last_ready_wall_time = now
            self.ready_message_count += 1


def report(
    passed: bool,
    description: str,
) -> bool:
    """Print one human-readable acceptance result."""

    if passed:
        print(f'PASS: {description}')
    else:
        print(f'STOP: {description}')

    return passed


def main(args=None) -> None:
    """Run all Section 05-06.08 acceptance checks."""

    rclpy.init(args=args)

    validator = PelvisImuEstimatorValidator()

    timeout_sec = 30.0
    start_time = time.monotonic()

    print(
        'INFO: Waiting up to 30 seconds for '
        'a calibrated pelvis IMU estimate...'
    )

    while (
        time.monotonic() - start_time < timeout_sec
        and validator.ready_message_count < 100
    ):
        rclpy.spin_once(
            validator,
            timeout_sec=0.05,
        )

    checks: List[bool] = []

    node_names = validator.get_node_names()

    checks.append(
        report(
            'pelvis_imu_estimator' in node_names,
            '/pelvis_imu_estimator is present in the ROS graph',
        )
    )

    subscriptions = []

    try:
        subscriptions = (
            validator.get_subscriber_names_and_types_by_node(
                'pelvis_imu_estimator',
                '/',
            )
        )
    except Exception as exception:
        print(
            'STOP: Could not inspect estimator subscriptions: '
            f'{type(exception).__name__}: {exception}'
        )

    subscribed_topic_names = [
        topic_name
        for topic_name, _topic_types in subscriptions
    ]

    checks.append(
        report(
            '/humanoid/state/synchronized'
            in subscribed_topic_names,
            (
                'estimator subscribes to '
                '/humanoid/state/synchronized'
            ),
        )
    )

    forbidden_fragments = [
        'foot_ft',
        'wrench',
        'force_z',
        '/cop',
        'center_of_pressure',
    ]

    forbidden_subscriptions = [
        topic_name
        for topic_name in subscribed_topic_names
        if any(
            fragment in topic_name.lower()
            for fragment in forbidden_fragments
        )
    ]

    checks.append(
        report(
            not forbidden_subscriptions,
            (
                'estimator has no foot F/T, wrench, force-z, '
                'or center-of-pressure subscription'
            ),
        )
    )

    checks.append(
        report(
            validator.last_message is not None,
            '/humanoid/state/pelvis_imu produced a message',
        )
    )

    checks.append(
        report(
            validator.ready_message_count >= 20,
            'estimator produced multiple calibrated valid messages',
        )
    )

    message = validator.last_message

    if message is not None:
        checks.append(
            report(
                message.calibration_state
                == PelvisImuState.CALIBRATION_READY,
                'calibration_state is READY',
            )
        )

        checks.append(
            report(
                message.bias_valid,
                'gyro bias is valid',
            )
        )

        checks.append(
            report(
                message.estimate_valid,
                'pelvis attitude estimate is valid',
            )
        )

        numeric_values = [
            message.source_age_sec,
            message.dt_sec,
            message.orientation.x,
            message.orientation.y,
            message.orientation.z,
            message.orientation.w,
            message.angular_velocity.x,
            message.angular_velocity.y,
            message.angular_velocity.z,
            message.linear_acceleration.x,
            message.linear_acceleration.y,
            message.linear_acceleration.z,
            message.gyro_bias.x,
            message.gyro_bias.y,
            message.gyro_bias.z,
            message.roll,
            message.pitch,
            message.yaw,
            message.roll_rate,
            message.pitch_rate,
            message.yaw_rate,
            message.acceleration_norm,
        ]

        checks.append(
            report(
                all(
                    math.isfinite(float(value))
                    for value in numeric_values
                ),
                'all published estimator values are finite',
            )
        )

        quaternion_norm = math.sqrt(
            message.orientation.x * message.orientation.x
            + message.orientation.y * message.orientation.y
            + message.orientation.z * message.orientation.z
            + message.orientation.w * message.orientation.w
        )

        checks.append(
            report(
                0.999 <= quaternion_norm <= 1.001,
                (
                    'orientation quaternion is normalized '
                    f'(norm={quaternion_norm:.9f})'
                ),
            )
        )

        checks.append(
            report(
                0.0005
                <= message.dt_sec
                <= 0.0500,
                (
                    'integration time step is valid '
                    f'(dt={message.dt_sec:.9f} s)'
                ),
            )
        )

        checks.append(
            report(
                abs(message.roll) < 0.50,
                (
                    'standing roll is within the initial '
                    f'acceptance range ({message.roll:.6f} rad)'
                ),
            )
        )

        checks.append(
            report(
                abs(message.pitch) < 0.50,
                (
                    'standing pitch is within the initial '
                    f'acceptance range ({message.pitch:.6f} rad)'
                ),
            )
        )

        checks.append(
            report(
                abs(
                    message.acceleration_norm - 9.80665
                ) < 2.0,
                (
                    'acceleration magnitude is physically plausible '
                    f'({message.acceleration_norm:.6f} m/s^2)'
                ),
            )
        )

        checks.append(
            report(
                bool(message.status_message),
                'status_message is populated',
            )
        )

    measured_rate_hz = 0.0

    if (
        validator.ready_message_count >= 2
        and validator.first_ready_wall_time is not None
        and validator.last_ready_wall_time is not None
    ):
        duration = (
            validator.last_ready_wall_time
            - validator.first_ready_wall_time
        )

        if duration > 0.0:
            measured_rate_hz = (
                validator.ready_message_count - 1
            ) / duration

    checks.append(
        report(
            measured_rate_hz >= 100.0,
            (
                'calibrated output rate is at least 100 Hz '
                f'({measured_rate_hz:.2f} Hz measured)'
            ),
        )
    )

    print()
    print(
        f'INFO: Total messages observed: '
        f'{validator.total_message_count}'
    )
    print(
        f'INFO: Ready and valid messages observed: '
        f'{validator.ready_message_count}'
    )
    print(
        f'INFO: Measured calibrated output rate: '
        f'{measured_rate_hz:.2f} Hz'
    )

    if checks and all(checks):
        print()
        print(
            'PASS: Section 05-06.08 pelvis IMU estimator '
            'acceptance completed successfully.'
        )
    else:
        print()
        print(
            'STOP: Section 05-06.08 acceptance has one or more '
            'failed conditions. Do not continue to Section 05-06.09.'
        )

    validator.destroy_node()

    if rclpy.ok():
        rclpy.shutdown()


if __name__ == '__main__':
    main()
