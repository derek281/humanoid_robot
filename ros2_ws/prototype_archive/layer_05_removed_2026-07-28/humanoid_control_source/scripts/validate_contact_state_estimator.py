#!/usr/bin/env python3

"""
Acceptance validator for Section 05-06.09.

The stationary MuJoCo robot must produce a valid DOUBLE_SUPPORT state
without any F/T, wrench, force-z, or center-of-pressure subscription.
"""

import math
import time
from typing import List, Optional

import rclpy
from humanoid_control_msgs.msg import ContactState
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)


class ContactStateValidator(Node):
    """Collect valid contact-state messages and inspect the ROS graph."""

    def __init__(self) -> None:
        super().__init__('contact_state_estimator_validator')

        qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=100,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.subscription = self.create_subscription(
            ContactState,
            '/humanoid/state/contact',
            self.callback,
            qos,
        )

        self.last_message: Optional[ContactState] = None
        self.total_messages = 0
        self.valid_messages = 0

        self.first_valid_wall_time: Optional[float] = None
        self.last_valid_wall_time: Optional[float] = None

    def callback(self, message: ContactState) -> None:
        """Record received output and timing."""

        self.last_message = message
        self.total_messages += 1

        if message.estimate_valid:
            now = time.monotonic()

            if self.first_valid_wall_time is None:
                self.first_valid_wall_time = now

            self.last_valid_wall_time = now
            self.valid_messages += 1


def report(passed: bool, text: str) -> bool:
    """Print one acceptance result."""

    if passed:
        print(f'PASS: {text}')
    else:
        print(f'STOP: {text}')

    return passed


def main(args=None) -> None:
    """Run all Section 05-06.09 stationary acceptance checks."""

    rclpy.init(args=args)

    validator = ContactStateValidator()

    print(
        'INFO: Waiting up to 20 seconds for '
        'a valid stationary contact state.'
    )

    start_time = time.monotonic()

    while (
        time.monotonic() - start_time < 20.0
        and validator.valid_messages < 100
    ):
        rclpy.spin_once(
            validator,
            timeout_sec=0.05,
        )

    checks: List[bool] = []

    node_names = validator.get_node_names()

    node_exists = 'contact_state_estimator' in node_names

    checks.append(
        report(
            node_exists,
            '/contact_state_estimator is present in the ROS graph',
        )
    )

    subscriptions = []

    if node_exists:
        try:
            subscriptions = (
                validator.get_subscriber_names_and_types_by_node(
                    'contact_state_estimator',
                    '/',
                )
            )
        except Exception as exception:
            print(
                'STOP: Could not inspect estimator subscriptions: '
                f'{type(exception).__name__}: {exception}'
            )

    subscribed_topics = [
        topic_name
        for topic_name, _types in subscriptions
    ]

    checks.append(
        report(
            '/humanoid/state/synchronized' in subscribed_topics,
            'estimator subscribes to synchronized HumanoidState',
        )
    )

    checks.append(
        report(
            '/humanoid/state/pelvis_imu' in subscribed_topics,
            'estimator subscribes to calibrated PelvisImuState',
        )
    )

    forbidden_fragments = [
        'foot_ft',
        'wrench',
        'force_z',
        '/cop',
        'center_of_pressure',
    ]

    forbidden_topics = [
        topic_name
        for topic_name in subscribed_topics
        if any(
            fragment in topic_name.lower()
            for fragment in forbidden_fragments
        )
    ]

    checks.append(
        report(
            node_exists and not forbidden_topics,
            (
                'estimator has no F/T, wrench, force-z, '
                'or center-of-pressure subscription'
            ),
        )
    )

    checks.append(
        report(
            validator.last_message is not None,
            '/humanoid/state/contact produced a message',
        )
    )

    checks.append(
        report(
            validator.valid_messages >= 20,
            'estimator produced multiple valid contact messages',
        )
    )

    message = validator.last_message

    if message is not None:
        checks.append(
            report(
                message.support_mode
                == ContactState.SUPPORT_DOUBLE,
                'stationary robot is classified as DOUBLE_SUPPORT',
            )
        )

        checks.append(
            report(
                message.left_contact,
                'left contact is true during stationary standing',
            )
        )

        checks.append(
            report(
                message.right_contact,
                'right contact is true during stationary standing',
            )
        )

        checks.append(
            report(
                message.synchronized_inputs,
                'HumanoidState and PelvisImuState are synchronized',
            )
        )

        checks.append(
            report(
                message.estimate_valid,
                'contact-state estimate is valid',
            )
        )

        checks.append(
            report(
                message.pelvis_stationary,
                'pelvis estimator reports stationary state',
            )
        )

        checks.append(
            report(
                message.evidence_mode
                == ContactState.EVIDENCE_STATIONARY_DOUBLE_SUPPORT,
                'double support uses stationary-state evidence',
            )
        )

        numeric_values = [
            message.source_age_sec,
            message.support_state_age_sec,
            message.left_contact_confidence,
            message.right_contact_confidence,
            message.left_leg_speed,
            message.right_leg_speed,
            message.pelvis_roll,
            message.pelvis_pitch,
        ]

        checks.append(
            report(
                all(
                    math.isfinite(float(value))
                    for value in numeric_values
                ),
                'all contact-state numeric values are finite',
            )
        )

        checks.append(
            report(
                0.0 <= message.left_contact_confidence <= 1.0
                and 0.0
                <= message.right_contact_confidence
                <= 1.0,
                'contact confidence values are within [0, 1]',
            )
        )

        checks.append(
            report(
                message.left_leg_speed <= 0.030,
                (
                    'left leg is below the configured support-speed '
                    f'limit ({message.left_leg_speed:.6f} rad/s)'
                ),
            )
        )

        checks.append(
            report(
                message.right_leg_speed <= 0.030,
                (
                    'right leg is below the configured support-speed '
                    f'limit ({message.right_leg_speed:.6f} rad/s)'
                ),
            )
        )

        checks.append(
            report(
                abs(message.pelvis_roll) <= 0.600
                and abs(message.pelvis_pitch) <= 0.600,
                'pelvis tilt is within the contact-classification limit',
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
        validator.valid_messages >= 2
        and validator.first_valid_wall_time is not None
        and validator.last_valid_wall_time is not None
    ):
        duration = (
            validator.last_valid_wall_time
            - validator.first_valid_wall_time
        )

        if duration > 0.0:
            measured_rate_hz = (
                validator.valid_messages - 1
            ) / duration

    checks.append(
        report(
            measured_rate_hz >= 100.0,
            (
                'valid contact output rate is at least 100 Hz '
                f'({measured_rate_hz:.2f} Hz measured)'
            ),
        )
    )

    print()
    print(f'INFO: Total messages: {validator.total_messages}')
    print(f'INFO: Valid messages: {validator.valid_messages}')
    print(f'INFO: Measured valid rate: {measured_rate_hz:.2f} Hz')

    if checks and all(checks):
        print()
        print(
            'PASS: Section 05-06.09 contact-state estimator '
            'acceptance completed successfully.'
        )
    else:
        print()
        print(
            'STOP: Section 05-06.09 acceptance has failed conditions. '
            'Do not continue to Section 05-06.10.'
        )

    validator.destroy_node()

    if rclpy.ok():
        rclpy.shutdown()


if __name__ == '__main__':
    main()
