#!/usr/bin/env python3

"""
Section 05-06.19 first floating-base controlled-standing test.

Control path
------------
/joint_states
    -> nominal_posture_hold_controller
    -> /safe_effort_controller/commands
    -> MuJoCo joint effort interfaces

Safety-monitor path
-------------------
/joint_states
/pelvis_imu_broadcaster/imu
/safe_effort_controller/commands

Important exclusions
--------------------
The test does not subscribe to:

- foot F/T;
- wrench;
- force-z;
- CoP;
- simulator contact force;
- simulator floating-base ground-truth pose.

The high-level standing command gate remains disarmed.

Test behavior
-------------
1. Pause MuJoCo.
2. Disarm and reset the standing-command gate.
3. Disable posture hold.
4. Reset the floating-base model.
5. Advance 40 deterministic steps for fresh feedback.
6. Enable nominal posture hold.
7. Advance 750 deterministic steps in 10-step batches.
8. Stop stepping immediately if an emergency bound is exceeded.
9. Disable posture hold.
10. Leave MuJoCo paused.
"""

from __future__ import annotations

import math
from pathlib import Path
import time
from typing import Optional

import rclpy
from mujoco_ros2_control_msgs.srv import (
    ResetWorld,
    SetPause,
    StepSimulation,
)
from rclpy.node import Node
from sensor_msgs.msg import Imu, JointState
from std_msgs.msg import Float64MultiArray
from std_srvs.srv import SetBool, Trigger
import yaml


CONTRACT_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/install/"
    "humanoid_control/share/humanoid_control/config/"
    "nominal_standing_pose.yaml"
)

POSTURE_CONFIG_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/install/"
    "humanoid_control/share/humanoid_control/config/"
    "nominal_posture_hold_controller.yaml"
)

INITIAL_FEEDBACK_STEPS = 40
BATCH_STEPS = 10
TOTAL_CONTROLLED_STEPS = 750

# Emergency bounds stop deterministic stepping immediately.
EMERGENCY_TILT_RAD = 0.40
EMERGENCY_JOINT_ERROR_RAD = 0.45
EMERGENCY_PELVIS_ANGULAR_SPEED_RADPS = 4.0

# Acceptance bounds for the complete 1.5-second run.
MAXIMUM_ACCEPTED_TILT_RAD = 0.25
FINAL_ACCEPTED_TILT_RAD = 0.15

MAXIMUM_ACCEPTED_JOINT_ERROR_RAD = 0.30
FINAL_ACCEPTED_JOINT_ERROR_RAD = 0.15

FINAL_ACCEPTED_JOINT_SPEED_RADPS = 1.0
FINAL_ACCEPTED_PELVIS_ANGULAR_SPEED_RADPS = 1.0

QUATERNION_NORM_MINIMUM = 0.999
QUATERNION_NORM_MAXIMUM = 1.001


class FirstControlledStandingTest(Node):
    """Coordinate services and audit standing feedback."""

    def __init__(self) -> None:
        super().__init__(
            "section_05_06_19_first_controlled_standing_test"
        )

        contract = yaml.safe_load(
            CONTRACT_PATH.read_text(
                encoding="utf-8"
            )
        )[
            "section_05_06_17"
        ]

        self.controller_joint_names = [
            str(value)
            for value in contract[
                "controller_joint_names"
            ]
        ]

        nominal_positions = [
            float(value)
            for value in contract[
                "nominal_controller_positions_rad"
            ]
        ]

        self.nominal_by_joint = dict(
            zip(
                self.controller_joint_names,
                nominal_positions,
                strict=True,
            )
        )

        posture_configuration = yaml.safe_load(
            POSTURE_CONFIG_PATH.read_text(
                encoding="utf-8"
            )
        )[
            "nominal_posture_hold_controller"
        ][
            "ros__parameters"
        ]

        gains = posture_configuration[
            "gains"
        ]

        self.effort_limit_by_joint = {
            joint_name: float(
                gains[
                    joint_name
                ][
                    "effort_limit"
                ]
            )
            for joint_name
            in self.controller_joint_names
        }

        self.latest_joint_state: Optional[
            JointState
        ] = None

        self.latest_imu: Optional[
            Imu
        ] = None

        self.latest_effort_command: Optional[
            list[float]
        ] = None

        self.joint_message_count = 0
        self.imu_message_count = 0
        self.command_message_count = 0

        self.invalid_effort_command_seen = False

        # Peak values are retained for post-test diagnosis. They do not
        # modify the controller or any acceptance threshold.
        self.maximum_absolute_error_by_joint = {
            joint_name: 0.0
            for joint_name
            in self.controller_joint_names
        }

        self.maximum_absolute_effort_by_joint = {
            joint_name: 0.0
            for joint_name
            in self.controller_joint_names
        }

        self.joint_subscription = (
            self.create_subscription(
                JointState,
                "/joint_states",
                self._joint_callback,
                100,
            )
        )

        self.imu_subscription = (
            self.create_subscription(
                Imu,
                "/pelvis_imu_broadcaster/imu",
                self._imu_callback,
                100,
            )
        )

        self.command_subscription = (
            self.create_subscription(
                Float64MultiArray,
                "/safe_effort_controller/commands",
                self._command_callback,
                100,
            )
        )

        self.pause_client = self.create_client(
            SetPause,
            "/mujoco_ros2_control_node/set_pause",
        )

        self.reset_world_client = self.create_client(
            ResetWorld,
            "/mujoco_ros2_control_node/reset_world",
        )

        self.step_client = self.create_client(
            StepSimulation,
            "/mujoco_ros2_control_node/step_simulation",
        )

        self.posture_enable_client = self.create_client(
            SetBool,
            "/nominal_posture_hold_controller/enable",
        )

        self.gate_arm_client = self.create_client(
            SetBool,
            "/standing_command_gate/set_armed",
        )

        self.gate_reset_client = self.create_client(
            Trigger,
            "/standing_command_gate/reset",
        )

    def _joint_callback(
        self,
        message: JointState,
    ) -> None:
        """Store the latest complete joint-state message."""

        self.latest_joint_state = message
        self.joint_message_count += 1

    def _imu_callback(
        self,
        message: Imu,
    ) -> None:
        """Store the latest raw pelvis IMU message."""

        self.latest_imu = message
        self.imu_message_count += 1

    def _command_callback(
        self,
        message: Float64MultiArray,
    ) -> None:
        """Audit effort dimensions, finiteness, and limits."""

        values = [
            float(value)
            for value in message.data
        ]

        self.latest_effort_command = values
        self.command_message_count += 1

        if len(values) != 23:
            self.invalid_effort_command_seen = True
            return

        for joint_name, effort in zip(
            self.controller_joint_names,
            values,
            strict=True,
        ):
            if not math.isfinite(effort):
                self.invalid_effort_command_seen = True
                continue

            self.maximum_absolute_effort_by_joint[
                joint_name
            ] = max(
                self.maximum_absolute_effort_by_joint[
                    joint_name
                ],
                abs(effort),
            )

            if abs(effort) > (
                self.effort_limit_by_joint[
                    joint_name
                ]
                + 1.0e-6
            ):
                self.invalid_effort_command_seen = True

    def call_service(
        self,
        client,
        request,
        service_name: str,
        timeout_sec: float = 10.0,
    ):
        """Call one required service with bounded waiting."""

        if not client.wait_for_service(
            timeout_sec=timeout_sec,
        ):
            raise RuntimeError(
                f"Service unavailable: {service_name}"
            )

        future = client.call_async(
            request
        )

        rclpy.spin_until_future_complete(
            self,
            future,
            timeout_sec=timeout_sec,
        )

        if not future.done():
            raise RuntimeError(
                f"Service timed out: {service_name}"
            )

        if future.exception() is not None:
            raise RuntimeError(
                f"Service failed: {service_name}: "
                f"{future.exception()}"
            )

        return future.result()

    def spin_for(
        self,
        duration_sec: float,
    ) -> None:
        """Process ROS callbacks for bounded wall time."""

        deadline = time.monotonic() + duration_sec

        while (
            rclpy.ok()
            and time.monotonic() < deadline
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.01,
            )

    def step_and_wait(
        self,
        steps: int,
    ) -> None:
        """Advance MuJoCo and require fresh joint and IMU data."""

        joint_count_before = self.joint_message_count
        imu_count_before = self.imu_message_count

        request = StepSimulation.Request()
        request.steps = int(steps)

        response = self.call_service(
            self.step_client,
            request,
            "/mujoco_ros2_control_node/step_simulation",
        )

        if not response.success:
            raise RuntimeError(
                response.message
            )

        deadline = time.monotonic() + 1.0

        while (
            rclpy.ok()
            and time.monotonic() < deadline
            and (
                self.joint_message_count
                <= joint_count_before
                or self.imu_message_count
                <= imu_count_before
            )
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.01,
            )

        if (
            self.joint_message_count
            <= joint_count_before
        ):
            raise RuntimeError(
                "No fresh JointState after deterministic stepping"
            )

        if (
            self.imu_message_count
            <= imu_count_before
        ):
            raise RuntimeError(
                "No fresh pelvis IMU after deterministic stepping"
            )

    def joint_metrics(
        self,
    ) -> tuple[float, float]:
        """Return maximum position error and speed."""

        if self.latest_joint_state is None:
            raise RuntimeError(
                "No JointState is available"
            )

        message = self.latest_joint_state

        if len(message.name) != len(
            set(message.name)
        ):
            raise RuntimeError(
                "JointState contains duplicate names"
            )

        position_by_joint = {}
        velocity_by_joint = {}

        for index, joint_name in enumerate(
            message.name
        ):
            if joint_name not in self.nominal_by_joint:
                continue

            if index >= len(message.position):
                continue

            position = float(
                message.position[index]
            )

            if not math.isfinite(position):
                continue

            if index >= len(message.velocity):
                continue

            velocity = float(
                message.velocity[index]
            )

            if not math.isfinite(velocity):
                continue

            position_by_joint[
                joint_name
            ] = position

            velocity_by_joint[
                joint_name
            ] = velocity

        expected_joint_set = set(
            self.controller_joint_names
        )

        if set(position_by_joint) != expected_joint_set:
            raise RuntimeError(
                "JointState does not contain all 23 controlled positions"
            )

        if set(velocity_by_joint) != expected_joint_set:
            raise RuntimeError(
                "JointState does not contain all 23 controlled velocities"
            )

        # Keep current error separate from historical peak error.
        # The current value is used by emergency and final-state checks,
        # while the historical value is retained only for diagnostics.
        current_absolute_error_by_joint = {}

        for joint_name in self.controller_joint_names:
            absolute_error = abs(
                position_by_joint[joint_name]
                - self.nominal_by_joint[joint_name]
            )

            current_absolute_error_by_joint[
                joint_name
            ] = absolute_error

            self.maximum_absolute_error_by_joint[
                joint_name
            ] = max(
                self.maximum_absolute_error_by_joint[
                    joint_name
                ],
                absolute_error,
            )

        maximum_error = max(
            current_absolute_error_by_joint.values()
        )

        maximum_speed = max(
            abs(
                velocity_by_joint[joint_name]
            )
            for joint_name
            in self.controller_joint_names
        )

        return (
            maximum_error,
            maximum_speed,
        )

    def imu_metrics(
        self,
    ) -> tuple[
        float,
        float,
        float,
        float,
    ]:
        """Return roll, pitch, angular-speed norm, and quaternion norm."""

        if self.latest_imu is None:
            raise RuntimeError(
                "No pelvis IMU is available"
            )

        orientation = self.latest_imu.orientation

        x = float(orientation.x)
        y = float(orientation.y)
        z = float(orientation.z)
        w = float(orientation.w)

        quaternion_values = [
            x,
            y,
            z,
            w,
        ]

        if not all(
            math.isfinite(value)
            for value in quaternion_values
        ):
            raise RuntimeError(
                "Pelvis quaternion contains non-finite values"
            )

        quaternion_norm = math.sqrt(
            sum(
                value * value
                for value in quaternion_values
            )
        )

        if quaternion_norm <= 1.0e-12:
            raise RuntimeError(
                "Pelvis quaternion norm is zero"
            )

        x /= quaternion_norm
        y /= quaternion_norm
        z /= quaternion_norm
        w /= quaternion_norm

        roll = math.atan2(
            2.0 * (
                w * x
                + y * z
            ),
            1.0
            - 2.0 * (
                x * x
                + y * y
            ),
        )

        pitch_argument = (
            2.0
            * (
                w * y
                - z * x
            )
        )

        pitch = math.asin(
            max(
                -1.0,
                min(
                    1.0,
                    pitch_argument,
                ),
            )
        )

        angular_velocity = (
            self.latest_imu.angular_velocity
        )

        angular_values = [
            float(angular_velocity.x),
            float(angular_velocity.y),
            float(angular_velocity.z),
        ]

        if not all(
            math.isfinite(value)
            for value in angular_values
        ):
            raise RuntimeError(
                "Pelvis angular velocity contains non-finite values"
            )

        angular_speed = math.sqrt(
            sum(
                value * value
                for value in angular_values
            )
        )

        return (
            roll,
            pitch,
            angular_speed,
            quaternion_norm,
        )


rclpy.init()
node = FirstControlledStandingTest()

test_passed = False
failure_reason = ""

total_steps = 0
maximum_tilt = 0.0
maximum_joint_error = 0.0
maximum_joint_speed = 0.0
maximum_pelvis_angular_speed = 0.0

final_roll = math.nan
final_pitch = math.nan
final_joint_error = math.nan
final_joint_speed = math.nan
final_angular_speed = math.nan
final_quaternion_norm = math.nan

try:
    # --------------------------------------------------------------
    # The high-level COM command must remain disconnected and disarmed.
    # --------------------------------------------------------------
    gate_request = SetBool.Request()
    gate_request.data = False

    gate_response = node.call_service(
        node.gate_arm_client,
        gate_request,
        "/standing_command_gate/set_armed",
    )

    if not gate_response.success:
        raise RuntimeError(
            gate_response.message
        )

    gate_reset_response = node.call_service(
        node.gate_reset_client,
        Trigger.Request(),
        "/standing_command_gate/reset",
    )

    if not gate_reset_response.success:
        raise RuntimeError(
            gate_reset_response.message
        )

    print(
        "PASS: Standing command gate is DISARMED"
    )

    # --------------------------------------------------------------
    # Pause and disable all posture effort before resetting.
    # --------------------------------------------------------------
    pause_request = SetPause.Request()
    pause_request.paused = True

    pause_response = node.call_service(
        node.pause_client,
        pause_request,
        "/mujoco_ros2_control_node/set_pause",
    )

    if not pause_response.success:
        raise RuntimeError(
            pause_response.message
        )

    disable_request = SetBool.Request()
    disable_request.data = False

    disable_response = node.call_service(
        node.posture_enable_client,
        disable_request,
        "/nominal_posture_hold_controller/enable",
    )

    if not disable_response.success:
        raise RuntimeError(
            disable_response.message
        )

    reset_request = ResetWorld.Request()
    reset_request.keyframe = ""

    reset_response = node.call_service(
        node.reset_world_client,
        reset_request,
        "/mujoco_ros2_control_node/reset_world",
    )

    if not reset_response.success:
        raise RuntimeError(
            reset_response.message
        )

    print(
        f"PASS: Floating-base world reset: "
        f"{reset_response.message}"
    )

    # --------------------------------------------------------------
    # Produce fresh post-reset feedback while still paused.
    # --------------------------------------------------------------
    node.step_and_wait(
        INITIAL_FEEDBACK_STEPS
    )

    initial_joint_error, initial_joint_speed = (
        node.joint_metrics()
    )

    (
        initial_roll,
        initial_pitch,
        initial_angular_speed,
        initial_quaternion_norm,
    ) = node.imu_metrics()

    initial_tilt = max(
        abs(initial_roll),
        abs(initial_pitch),
    )

    print()
    print("Initial floating-base state")
    print("=" * 78)
    print(
        f"Roll:                         "
        f"{initial_roll:+.9f} rad"
    )
    print(
        f"Pitch:                        "
        f"{initial_pitch:+.9f} rad"
    )
    print(
        f"Maximum joint error:          "
        f"{initial_joint_error:.9f} rad"
    )
    print(
        f"Maximum joint speed:          "
        f"{initial_joint_speed:.9f} rad/s"
    )
    print(
        f"Pelvis angular speed:         "
        f"{initial_angular_speed:.9f} rad/s"
    )
    print(
        f"Quaternion norm:              "
        f"{initial_quaternion_norm:.9f}"
    )

    if initial_tilt > 0.20:
        raise RuntimeError(
            "Initial pelvis tilt exceeds 0.20 rad"
        )

    if initial_joint_error > 0.15:
        raise RuntimeError(
            "Initial joint error exceeds 0.15 rad"
        )

    # --------------------------------------------------------------
    # Enable the validated Section 05-06.18 posture controller.
    # --------------------------------------------------------------
    enable_request = SetBool.Request()
    enable_request.data = True

    enable_response = node.call_service(
        node.posture_enable_client,
        enable_request,
        "/nominal_posture_hold_controller/enable",
    )

    if not enable_response.success:
        raise RuntimeError(
            enable_response.message
        )

    print()
    print(
        f"PASS: Posture hold enabled: "
        f"{enable_response.message}"
    )

    # --------------------------------------------------------------
    # Advance the floating-base model in bounded batches.
    # Between calls, MuJoCo remains paused, allowing immediate abort.
    # --------------------------------------------------------------
    emergency_stop = False

    while total_steps < TOTAL_CONTROLLED_STEPS:
        node.step_and_wait(
            BATCH_STEPS
        )

        total_steps += BATCH_STEPS

        joint_error, joint_speed = (
            node.joint_metrics()
        )

        (
            roll,
            pitch,
            angular_speed,
            quaternion_norm,
        ) = node.imu_metrics()

        tilt = max(
            abs(roll),
            abs(pitch),
        )

        maximum_tilt = max(
            maximum_tilt,
            tilt,
        )

        maximum_joint_error = max(
            maximum_joint_error,
            joint_error,
        )

        maximum_joint_speed = max(
            maximum_joint_speed,
            joint_speed,
        )

        maximum_pelvis_angular_speed = max(
            maximum_pelvis_angular_speed,
            angular_speed,
        )

        final_roll = roll
        final_pitch = pitch
        final_joint_error = joint_error
        final_joint_speed = joint_speed
        final_angular_speed = angular_speed
        final_quaternion_norm = quaternion_norm

        if total_steps % 50 == 0:
            maximum_effort = 0.0

            if node.latest_effort_command:
                maximum_effort = max(
                    abs(value)
                    for value
                    in node.latest_effort_command
                )

            print(
                f"steps={total_steps:4d}, "
                f"roll={roll:+.5f}, "
                f"pitch={pitch:+.5f}, "
                f"joint_error={joint_error:.5f}, "
                f"joint_speed={joint_speed:.5f}, "
                f"pelvis_rate={angular_speed:.5f}, "
                f"max_effort={maximum_effort:.5f}"
            )

        if (
            quaternion_norm
            < 0.98
            or quaternion_norm
            > 1.02
        ):
            failure_reason = (
                "Emergency stop: invalid pelvis quaternion norm"
            )
            emergency_stop = True

        elif tilt > EMERGENCY_TILT_RAD:
            failure_reason = (
                "Emergency stop: pelvis tilt exceeded "
                f"{EMERGENCY_TILT_RAD:.2f} rad"
            )
            emergency_stop = True

        elif joint_error > EMERGENCY_JOINT_ERROR_RAD:
            failure_reason = (
                "Emergency stop: joint error exceeded "
                f"{EMERGENCY_JOINT_ERROR_RAD:.2f} rad"
            )
            emergency_stop = True

        elif (
            angular_speed
            > EMERGENCY_PELVIS_ANGULAR_SPEED_RADPS
        ):
            failure_reason = (
                "Emergency stop: pelvis angular speed exceeded "
                f"{EMERGENCY_PELVIS_ANGULAR_SPEED_RADPS:.2f} rad/s"
            )
            emergency_stop = True

        elif node.invalid_effort_command_seen:
            failure_reason = (
                "Emergency stop: invalid or over-limit effort "
                "command observed"
            )
            emergency_stop = True

        if emergency_stop:
            print(
                f"STOP: {failure_reason}"
            )
            break

    # --------------------------------------------------------------
    # Acceptance evaluation.
    # --------------------------------------------------------------
    duration_pass = bool(
        total_steps
        == TOTAL_CONTROLLED_STEPS
    )

    maximum_tilt_pass = bool(
        maximum_tilt
        <= MAXIMUM_ACCEPTED_TILT_RAD
    )

    final_tilt_pass = bool(
        max(
            abs(final_roll),
            abs(final_pitch),
        )
        <= FINAL_ACCEPTED_TILT_RAD
    )

    maximum_joint_error_pass = bool(
        maximum_joint_error
        <= MAXIMUM_ACCEPTED_JOINT_ERROR_RAD
    )

    final_joint_error_pass = bool(
        final_joint_error
        <= FINAL_ACCEPTED_JOINT_ERROR_RAD
    )

    final_joint_speed_pass = bool(
        final_joint_speed
        <= FINAL_ACCEPTED_JOINT_SPEED_RADPS
    )

    final_pelvis_rate_pass = bool(
        final_angular_speed
        <= FINAL_ACCEPTED_PELVIS_ANGULAR_SPEED_RADPS
    )

    quaternion_pass = bool(
        QUATERNION_NORM_MINIMUM
        <= final_quaternion_norm
        <= QUATERNION_NORM_MAXIMUM
    )

    command_pass = bool(
        node.command_message_count > 0
        and node.latest_effort_command is not None
        and len(node.latest_effort_command) == 23
        and not node.invalid_effort_command_seen
    )

    print()
    print("Section 05-06.19 controlled-standing result")
    print("=" * 78)
    print(
        f"Controlled steps completed:   "
        f"{total_steps}/{TOTAL_CONTROLLED_STEPS}"
    )
    print(
        f"Controlled simulated time:    "
        f"{total_steps * 0.002:.3f} s"
    )
    print(
        f"Maximum pelvis tilt:          "
        f"{maximum_tilt:.9f} rad"
    )
    print(
        f"Final roll:                   "
        f"{final_roll:+.9f} rad"
    )
    print(
        f"Final pitch:                  "
        f"{final_pitch:+.9f} rad"
    )
    print(
        f"Maximum joint error:          "
        f"{maximum_joint_error:.9f} rad"
    )
    print(
        f"Final joint error:            "
        f"{final_joint_error:.9f} rad"
    )
    print(
        f"Maximum joint speed:          "
        f"{maximum_joint_speed:.9f} rad/s"
    )
    print(
        f"Final joint speed:            "
        f"{final_joint_speed:.9f} rad/s"
    )
    print(
        f"Maximum pelvis angular speed: "
        f"{maximum_pelvis_angular_speed:.9f} rad/s"
    )
    print(
        f"Final pelvis angular speed:   "
        f"{final_angular_speed:.9f} rad/s"
    )
    print(
        f"Final quaternion norm:        "
        f"{final_quaternion_norm:.9f}"
    )
    print(
        f"Effort-command messages:      "
        f"{node.command_message_count}"
    )

    print()
    print("Largest per-joint position errors")
    print("-" * 78)

    for joint_name, peak_error in sorted(
        node.maximum_absolute_error_by_joint.items(),
        key=lambda item: item[1],
        reverse=True,
    )[:8]:
        print(
            f"{joint_name:<38} "
            f"{peak_error:.9f} rad"
        )

    print()
    print("Largest per-joint effort commands")
    print("-" * 78)

    for joint_name, peak_effort in sorted(
        node.maximum_absolute_effort_by_joint.items(),
        key=lambda item: item[1],
        reverse=True,
    )[:8]:
        effort_limit = node.effort_limit_by_joint[
            joint_name
        ]

        utilization = (
            100.0
            * peak_effort
            / effort_limit
        )

        print(
            f"{joint_name:<38} "
            f"peak={peak_effort:.9f}, "
            f"limit={effort_limit:.9f}, "
            f"utilization={utilization:.2f}%"
        )

    checks = [
        (
            duration_pass,
            "Full 1.5-second deterministic standing window completed",
        ),
        (
            maximum_tilt_pass,
            "Maximum pelvis tilt remained within 0.25 rad",
        ),
        (
            final_tilt_pass,
            "Final pelvis tilt remained within 0.15 rad",
        ),
        (
            maximum_joint_error_pass,
            "Maximum joint error remained within 0.30 rad",
        ),
        (
            final_joint_error_pass,
            "Final joint error remained within 0.15 rad",
        ),
        (
            final_joint_speed_pass,
            "Final joint speed remained within 1.0 rad/s",
        ),
        (
            final_pelvis_rate_pass,
            "Final pelvis angular speed remained within 1.0 rad/s",
        ),
        (
            quaternion_pass,
            "Final pelvis quaternion norm is valid",
        ),
        (
            command_pass,
            "Observed effort commands were finite, bounded, and 23-dimensional",
        ),
    ]

    for passed, description in checks:
        if passed:
            print(
                f"PASS: {description}"
            )
        else:
            print(
                f"STOP: {description}"
            )

    test_passed = bool(
        all(
            passed
            for passed, _
            in checks
        )
    )

    if test_passed:
        print()
        print(
            "PASS: Section 05-06.19 first controlled "
            "floating-base standing accepted"
        )
    else:
        print()
        print(
            "STOP: Section 05-06.19 controlled-standing "
            "acceptance failed"
        )

except Exception as exception:
    failure_reason = (
        f"{type(exception).__name__}: {exception}"
    )

    print()
    print(
        f"STOP: Section 05-06.19 test aborted: "
        f"{failure_reason}"
    )

finally:
    # Always leave simulation paused and posture effort disabled.
    try:
        pause_request = SetPause.Request()
        pause_request.paused = True

        node.call_service(
            node.pause_client,
            pause_request,
            "/mujoco_ros2_control_node/set_pause",
        )

    except Exception as exception:
        print(
            "STOP: Could not enforce final paused state: "
            f"{exception}"
        )

    try:
        disable_request = SetBool.Request()
        disable_request.data = False

        node.call_service(
            node.posture_enable_client,
            disable_request,
            "/nominal_posture_hold_controller/enable",
        )

    except Exception as exception:
        print(
            "STOP: Could not enforce final posture disable: "
            f"{exception}"
        )

    print(
        "PASS: Final command request is posture DISABLED"
    )

    print(
        "PASS: Final simulation request is MuJoCo PAUSED"
    )

    node.destroy_node()

    if rclpy.ok():
        rclpy.shutdown()
