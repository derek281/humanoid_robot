#!/usr/bin/env python3

"""
Acceptance validator for Section 05-06.10.

The validator checks:
- the estimator node and required subscriptions;
- absence of F/T and simulator floating-base dependencies;
- model validity and positive total mass;
- finite pelvis-relative and leveled COM states;
- valid COM velocity;
- physically plausible standing values;
- sustained publication rate.
"""

import math
import time
from typing import List, Optional

import rclpy
from humanoid_control_msgs.msg import ComState
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)


class ComEstimatorValidator(Node):
    """Collect valid COM messages and inspect the ROS graph."""

    def __init__(self) -> None:
        super().__init__('kinematic_com_estimator_validator')

        qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=100,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.subscription = self.create_subscription(
            ComState,
            '/humanoid/state/com',
            self.callback,
            qos,
        )

        self.last_message: Optional[ComState] = None

        self.total_messages = 0
        self.valid_messages = 0

        self.first_valid_wall_time: Optional[float] = None
        self.last_valid_wall_time: Optional[float] = None

    def callback(self, message: ComState) -> None:
        """Record output messages and valid-message timing."""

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


def vector_norm(x_value: float, y_value: float, z_value: float) -> float:
    """Calculate a three-dimensional vector norm."""

    return math.sqrt(
        x_value * x_value
        + y_value * y_value
        + z_value * z_value
    )


def main(args=None) -> None:
    """Run Section 05-06.10 acceptance checks."""

    rclpy.init(args=args)

    validator = ComEstimatorValidator()

    print(
        'INFO: Waiting up to 20 seconds for '
        'a valid kinematic whole-body COM state.'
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
    node_exists = 'kinematic_com_estimator' in node_names

    checks.append(
        report(
            node_exists,
            '/kinematic_com_estimator is present in the ROS graph',
        )
    )

    subscriptions = []

    if node_exists:
        try:
            subscriptions = (
                validator.get_subscriber_names_and_types_by_node(
                    'kinematic_com_estimator',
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
        'floating_base_state',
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
                'estimator has no F/T, force-z, CoP, wrench, '
                'or simulator floating-base subscription'
            ),
        )
    )

    checks.append(
        report(
            validator.last_message is not None,
            '/humanoid/state/com produced a message',
        )
    )

    checks.append(
        report(
            validator.valid_messages >= 20,
            'estimator produced multiple valid COM messages',
        )
    )

    message = validator.last_message

    if message is not None:
        checks.append(
            report(
                message.robot_model_valid,
                'URDF mass and kinematic model is valid',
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
                message.pelvis_attitude_valid,
                'pelvis attitude input is valid',
            )
        )

        checks.append(
            report(
                message.velocity_valid,
                'COM velocity estimate is valid',
            )
        )

        checks.append(
            report(
                message.estimate_valid,
                'complete COM estimate is valid',
            )
        )

        numeric_values = [
            message.source_age_sec,
            message.dt_sec,
            message.position_pelvis.x,
            message.position_pelvis.y,
            message.position_pelvis.z,
            message.velocity_pelvis.x,
            message.velocity_pelvis.y,
            message.velocity_pelvis.z,
            message.position_level.x,
            message.position_level.y,
            message.position_level.z,
            message.velocity_level.x,
            message.velocity_level.y,
            message.velocity_level.z,
            message.total_mass_kg,
        ]

        checks.append(
            report(
                all(
                    math.isfinite(float(value))
                    for value in numeric_values
                ),
                'all COM state numeric values are finite',
            )
        )

        checks.append(
            report(
                1.0 < message.total_mass_kg < 200.0,
                (
                    'modeled total mass is physically plausible '
                    f'({message.total_mass_kg:.3f} kg)'
                ),
            )
        )

        checks.append(
            report(
                message.model_link_count >= 10,
                (
                    'model contains multiple connected links '
                    f'({message.model_link_count})'
                ),
            )
        )

        checks.append(
            report(
                message.inertial_link_count >= 5,
                (
                    'model contains multiple positive-mass links '
                    f'({message.inertial_link_count})'
                ),
            )
        )

        checks.append(
            report(
                message.resolved_joint_count >= 20,
                (
                    'most articulated joints are resolved '
                    f'({message.resolved_joint_count})'
                ),
            )
        )

        checks.append(
            report(
                message.zero_assumed_joint_count <= 2,
                (
                    'only the configured passive toe joints are '
                    f'zero-assumed ({message.zero_assumed_joint_count})'
                ),
            )
        )

        checks.append(
            report(
                abs(message.position_pelvis.x) < 1.0
                and abs(message.position_pelvis.y) < 1.0
                and abs(message.position_pelvis.z) < 2.0,
                (
                    'pelvis-relative COM position is plausible '
                    f'({message.position_pelvis.x:.4f}, '
                    f'{message.position_pelvis.y:.4f}, '
                    f'{message.position_pelvis.z:.4f}) m'
                ),
            )
        )

        pelvis_velocity_norm = vector_norm(
            message.velocity_pelvis.x,
            message.velocity_pelvis.y,
            message.velocity_pelvis.z,
        )

        checks.append(
            report(
                pelvis_velocity_norm < 0.25,
                (
                    'stationary COM velocity is below 0.25 m/s '
                    f'({pelvis_velocity_norm:.6f} m/s)'
                ),
            )
        )

        checks.append(
            report(
                message.level_frame_id == 'pelvis_level',
                'leveled COM frame identifier is pelvis_level',
            )
        )

        checks.append(
            report(
                0.0005 <= message.dt_sec <= 0.0500,
                (
                    'COM derivative time step is valid '
                    f'({message.dt_sec:.6f} s)'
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
                'valid COM output rate is at least 100 Hz '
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
            'PASS: Section 05-06.10 kinematic COM estimator '
            'acceptance completed successfully.'
        )
    else:
        print()
        print(
            'STOP: Section 05-06.10 acceptance has failed conditions. '
            'Do not continue to the next section.'
        )

    validator.destroy_node()

    if rclpy.ok():
        rclpy.shutdown()


if __name__ == '__main__':
    main()
