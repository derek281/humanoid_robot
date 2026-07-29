#!/usr/bin/env python3

"""
Diagnose HumanoidState, PelvisImuState, and ContactState immediately after
resetting ASIMOV v1 to its upright MuJoCo startup pose.

The diagnostic:
- pauses MuJoCo;
- resets to startup qpos0;
- resets only the contact estimator;
- advances 50 deterministic simulation steps;
- captures the synchronized state, pelvis estimate, and contact estimate;
- prints the first failing stage;
- leaves MuJoCo paused.

No F/T topic, joint command, actuator command, CAN command, or ros2_control
command is used.
"""

from __future__ import annotations

import collections
import time

import rclpy
from humanoid_control_msgs.msg import (
    ContactState,
    HumanoidState,
    PelvisImuState,
)
from mujoco_ros2_control_msgs.srv import (
    ResetWorld,
    SetPause,
    StepSimulation,
)
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from std_srvs.srv import Trigger


class ContactResetDiagnostic(Node):
    """Collect the first three mandatory state-estimation stages."""

    def __init__(self) -> None:
        super().__init__(
            'contact_reset_diagnostic'
        )

        qos = QoSProfile(
            depth=200,
            reliability=ReliabilityPolicy.RELIABLE,
        )

        self.latest_humanoid = None
        self.latest_pelvis = None
        self.latest_contact = None

        self.humanoid_count = 0
        self.valid_humanoid_count = 0

        self.pelvis_count = 0
        self.valid_pelvis_count = 0

        self.contact_count = 0
        self.valid_contact_count = 0

        self.pelvis_invalid_reasons = (
            collections.Counter()
        )

        self.contact_invalid_reasons = (
            collections.Counter()
        )

        self.humanoid_subscription = (
            self.create_subscription(
                HumanoidState,
                '/humanoid/state/synchronized',
                self.humanoid_callback,
                qos,
            )
        )

        self.pelvis_subscription = (
            self.create_subscription(
                PelvisImuState,
                '/humanoid/state/pelvis_imu',
                self.pelvis_callback,
                qos,
            )
        )

        self.contact_subscription = (
            self.create_subscription(
                ContactState,
                '/humanoid/state/contact',
                self.contact_callback,
                qos,
            )
        )

        self.pause_client = self.create_client(
            SetPause,
            '/mujoco_ros2_control_node/set_pause',
        )

        self.reset_world_client = self.create_client(
            ResetWorld,
            '/mujoco_ros2_control_node/reset_world',
        )

        self.step_client = self.create_client(
            StepSimulation,
            '/mujoco_ros2_control_node/step_simulation',
        )

        self.contact_reset_client = self.create_client(
            Trigger,
            '/contact_state_estimator/reset',
        )

    def humanoid_callback(
        self,
        message: HumanoidState,
    ) -> None:
        """Store synchronized robot-state messages."""

        self.latest_humanoid = message
        self.humanoid_count += 1

        if (
            message.joint_state_valid
            and message.imu_valid
            and message.synchronized
        ):
            self.valid_humanoid_count += 1

    def pelvis_callback(
        self,
        message: PelvisImuState,
    ) -> None:
        """Store processed pelvis-IMU messages."""

        self.latest_pelvis = message
        self.pelvis_count += 1

        if message.estimate_valid:
            self.valid_pelvis_count += 1
        else:
            reason = (
                message.status_message.strip()
                or 'No PelvisImuState status message'
            )

            self.pelvis_invalid_reasons[
                reason
            ] += 1

    def contact_callback(
        self,
        message: ContactState,
    ) -> None:
        """Store contact-estimator messages."""

        self.latest_contact = message
        self.contact_count += 1

        if message.estimate_valid:
            self.valid_contact_count += 1
        else:
            reason = (
                message.status_message.strip()
                or 'No ContactState status message'
            )

            self.contact_invalid_reasons[
                reason
            ] += 1

    def wait_for_service(
        self,
        client,
        service_name: str,
    ) -> bool:
        """Wait up to five seconds for one service."""

        deadline = time.monotonic() + 5.0

        while time.monotonic() < deadline:
            if client.wait_for_service(
                timeout_sec=0.2
            ):
                return True

        print(
            f'STOP: Service unavailable: {service_name}'
        )

        return False

    def call_service(
        self,
        client,
        request,
        service_name: str,
    ):
        """Call one service and return its response."""

        if not self.wait_for_service(
            client,
            service_name,
        ):
            return None

        future = client.call_async(
            request
        )

        rclpy.spin_until_future_complete(
            self,
            future,
            timeout_sec=5.0,
        )

        if not future.done():
            print(
                f'STOP: Service timed out: {service_name}'
            )
            return None

        try:
            response = future.result()
        except Exception as exception:
            print(
                f'STOP: Service failed: {service_name}: '
                f'{type(exception).__name__}: {exception}'
            )
            return None

        return response

    def spin_for(
        self,
        duration_sec: float,
    ) -> None:
        """Process ROS callbacks for a wall-clock duration."""

        deadline = (
            time.monotonic()
            + duration_sec
        )

        while time.monotonic() < deadline:
            rclpy.spin_once(
                self,
                timeout_sec=0.02,
            )

    def clear_observations(self) -> None:
        """Remove all messages collected before deterministic stepping."""

        self.latest_humanoid = None
        self.latest_pelvis = None
        self.latest_contact = None

        self.humanoid_count = 0
        self.valid_humanoid_count = 0

        self.pelvis_count = 0
        self.valid_pelvis_count = 0

        self.contact_count = 0
        self.valid_contact_count = 0

        self.pelvis_invalid_reasons.clear()
        self.contact_invalid_reasons.clear()


rclpy.init()

node = ContactResetDiagnostic()

simulator_operations_valid = True

# --------------------------------------------------------------
# Pause MuJoCo.
# --------------------------------------------------------------
pause_request = SetPause.Request()
pause_request.paused = True

pause_response = node.call_service(
    node.pause_client,
    pause_request,
    '/mujoco_ros2_control_node/set_pause',
)

if (
    pause_response is None
    or not pause_response.success
):
    print(
        'STOP: MuJoCo could not be paused.'
    )
    simulator_operations_valid = False
else:
    print(
        'PASS: MuJoCo paused: '
        f'{pause_response.message}'
    )

# --------------------------------------------------------------
# Restore the canonical upright startup pose.
# --------------------------------------------------------------
reset_request = ResetWorld.Request()
reset_request.keyframe = ''

reset_response = node.call_service(
    node.reset_world_client,
    reset_request,
    '/mujoco_ros2_control_node/reset_world',
)

if (
    reset_response is None
    or not reset_response.success
):
    print(
        'STOP: MuJoCo startup reset failed.'
    )
    simulator_operations_valid = False
else:
    print(
        'PASS: MuJoCo startup reset: '
        f'{reset_response.message}'
    )

# --------------------------------------------------------------
# Reset only contact persistence.
#
# Do not recalibrate the pelvis estimator in this diagnostic.
# Its existing validated gyro bias must remain available.
# --------------------------------------------------------------
contact_reset_response = node.call_service(
    node.contact_reset_client,
    Trigger.Request(),
    '/contact_state_estimator/reset',
)

if (
    contact_reset_response is None
    or not contact_reset_response.success
):
    print(
        'STOP: Contact-state estimator reset failed.'
    )
    simulator_operations_valid = False
else:
    print(
        'PASS: Contact-state estimator reset: '
        f'{contact_reset_response.message}'
    )

# Process all reset-transition messages, then discard them.
node.spin_for(
    0.30
)

node.clear_observations()

# --------------------------------------------------------------
# Advance exactly 50 simulation steps.
#
# With a 0.002-second MuJoCo timestep, this is approximately
# 0.1 seconds of simulated time.
# --------------------------------------------------------------
completed_steps = 0

for batch_index in range(10):
    step_request = StepSimulation.Request()
    step_request.steps = 5

    step_response = node.call_service(
        node.step_client,
        step_request,
        '/mujoco_ros2_control_node/step_simulation',
    )

    if (
        step_response is None
        or not step_response.success
    ):
        print(
            'STOP: Deterministic simulation step '
            f'batch {batch_index + 1} failed.'
        )

        simulator_operations_valid = False
        break

    completed_steps += 5

    node.spin_for(
        0.10
    )

# --------------------------------------------------------------
# Reassert the final paused state.
# --------------------------------------------------------------
final_pause_request = SetPause.Request()
final_pause_request.paused = True

final_pause_response = node.call_service(
    node.pause_client,
    final_pause_request,
    '/mujoco_ros2_control_node/set_pause',
)

if (
    final_pause_response is None
    or not final_pause_response.success
):
    print(
        'STOP: Could not confirm final paused state.'
    )
    simulator_operations_valid = False
else:
    print(
        'PASS: MuJoCo remains paused.'
    )

# --------------------------------------------------------------
# Print complete diagnostic evidence.
# --------------------------------------------------------------
print()
print('Post-reset input-chain diagnosis')
print('=' * 78)

print(
    f'Deterministic steps:       {completed_steps}'
)

print(
    f'HumanoidState messages:    {node.humanoid_count}'
)

print(
    f'Valid HumanoidState:       '
    f'{node.valid_humanoid_count}'
)

print(
    f'PelvisImuState messages:   {node.pelvis_count}'
)

print(
    f'Valid PelvisImuState:      '
    f'{node.valid_pelvis_count}'
)

print(
    f'ContactState messages:     {node.contact_count}'
)

print(
    f'Valid ContactState:        '
    f'{node.valid_contact_count}'
)

if node.latest_humanoid is None:
    print()
    print(
        'STOP: No HumanoidState was received.'
    )
else:
    humanoid = node.latest_humanoid

    print()
    print('Latest HumanoidState')
    print('-' * 78)

    print(
        f'joint_state_valid:         '
        f'{humanoid.joint_state_valid}'
    )

    print(
        f'imu_valid:                 '
        f'{humanoid.imu_valid}'
    )

    print(
        f'synchronized:              '
        f'{humanoid.synchronized}'
    )

    print(
        f'source_skew_sec:           '
        f'{humanoid.source_skew_sec}'
    )

    print(
        f'joint_age_sec:             '
        f'{humanoid.joint_age_sec}'
    )

    print(
        f'imu_age_sec:               '
        f'{humanoid.imu_age_sec}'
    )

if node.latest_pelvis is None:
    print()
    print(
        'STOP: No PelvisImuState was received.'
    )
else:
    pelvis = node.latest_pelvis

    print()
    print('Latest PelvisImuState')
    print('-' * 78)

    print(
        f'calibration_state:         '
        f'{pelvis.calibration_state}'
    )

    print(
        f'stationary:                '
        f'{pelvis.stationary}'
    )

    print(
        f'bias_valid:                '
        f'{pelvis.bias_valid}'
    )

    print(
        f'estimate_valid:            '
        f'{pelvis.estimate_valid}'
    )

    print(
        f'source_age_sec:            '
        f'{pelvis.source_age_sec}'
    )

    print(
        f'dt_sec:                    '
        f'{pelvis.dt_sec}'
    )

    print(
        f'roll:                      '
        f'{pelvis.roll}'
    )

    print(
        f'pitch:                     '
        f'{pelvis.pitch}'
    )

    print(
        f'status_message:            '
        f'{pelvis.status_message}'
    )

if node.latest_contact is None:
    print()
    print(
        'STOP: No ContactState was received.'
    )
else:
    contact = node.latest_contact

    print()
    print('Latest ContactState')
    print('-' * 78)

    print(
        f'support_mode:              '
        f'{contact.support_mode}'
    )

    print(
        f'left_contact:              '
        f'{contact.left_contact}'
    )

    print(
        f'right_contact:             '
        f'{contact.right_contact}'
    )

    print(
        f'synchronized_inputs:       '
        f'{contact.synchronized_inputs}'
    )

    print(
        f'pelvis_stationary:         '
        f'{contact.pelvis_stationary}'
    )

    print(
        f'candidate_sample_count:    '
        f'{contact.candidate_sample_count}'
    )

    print(
        f'left_leg_speed:            '
        f'{contact.left_leg_speed}'
    )

    print(
        f'right_leg_speed:           '
        f'{contact.right_leg_speed}'
    )

    print(
        f'evidence_mode:             '
        f'{contact.evidence_mode}'
    )

    print(
        f'estimate_valid:            '
        f'{contact.estimate_valid}'
    )

    print(
        f'status_message:            '
        f'{contact.status_message}'
    )

if node.pelvis_invalid_reasons:
    print()
    print('PelvisImuState invalid reasons')
    print('-' * 78)

    for reason, count in (
        node.pelvis_invalid_reasons.most_common()
    ):
        print(
            f'{count:5d} × {reason}'
        )

if node.contact_invalid_reasons:
    print()
    print('ContactState invalid reasons')
    print('-' * 78)

    for reason, count in (
        node.contact_invalid_reasons.most_common()
    ):
        print(
            f'{count:5d} × {reason}'
        )

print('=' * 78)

# --------------------------------------------------------------
# Determine the first failing stage.
# --------------------------------------------------------------
if not simulator_operations_valid:
    print(
        'STOP: One or more simulator operations failed.'
    )

elif node.humanoid_count == 0:
    print(
        'STOP: First failing stage is '
        '/humanoid/state/synchronized: no messages.'
    )

elif node.valid_humanoid_count == 0:
    print(
        'STOP: First failing stage is '
        '/humanoid/state/synchronized: '
        'all HumanoidState messages were invalid.'
    )

elif node.pelvis_count == 0:
    print(
        'STOP: First failing stage is '
        '/humanoid/state/pelvis_imu: no messages.'
    )

elif node.valid_pelvis_count == 0:
    print(
        'STOP: First failing stage is '
        '/humanoid/state/pelvis_imu: '
        'all PelvisImuState messages were invalid.'
    )

elif node.contact_count == 0:
    print(
        'STOP: First failing stage is '
        '/humanoid/state/contact: no messages.'
    )

elif node.valid_contact_count == 0:
    print(
        'STOP: First failing stage is '
        '/humanoid/state/contact: '
        'all ContactState messages were invalid.'
    )

else:
    print(
        'PASS: ContactState became valid within '
        'the bounded 50-step upright-reset window.'
    )

node.destroy_node()

if rclpy.ok():
    rclpy.shutdown()
