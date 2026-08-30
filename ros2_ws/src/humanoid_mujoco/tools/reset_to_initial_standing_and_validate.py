git#!/usr/bin/env python3

"""
Reset ASIMOV v1 to its initial upright pose and validate static geometry.

This tool intentionally leaves MuJoCo paused.

Mandatory validation
--------------------
- Pelvis IMU orientation is approximately upright.
- SupportPolygonState is valid double support.
- StabilityState is valid.
- COM projection is inside the support polygon.
- Static margin is positive.
- Standing command gate is DISARMED.
- Gated acceleration is exactly zero.

Safety
------
- No effort, position, velocity, CAN, ENCOS, or ros2_control command
  publisher is created.
- The command gate is explicitly disarmed.
- MuJoCo is left paused.
- F/T topics are not subscribed.
"""

from __future__ import annotations

import argparse
import math
import time
from typing import Optional

import rclpy
from humanoid_control_msgs.msg import (
    GatedStandingBalanceCommand,
    StabilityState,
    SupportPolygonState,
)
from mujoco_ros2_control_msgs.srv import (
    ResetWorld,
    SetPause,
    StepSimulation,
)
from rclpy.node import Node
from rclpy.qos import (
    QoSProfile,
    ReliabilityPolicy,
)
from sensor_msgs.msg import Imu
from std_srvs.srv import SetBool, Trigger


MAXIMUM_ABSOLUTE_ROLL_RAD = math.radians(10.0)
MAXIMUM_ABSOLUTE_PITCH_RAD = math.radians(10.0)
MINIMUM_STATIC_MARGIN_M = 0.010
MAXIMUM_TOTAL_STEP_COUNT = 250
STEPS_PER_BATCH = 10


def quaternion_to_roll_pitch(
    x_value: float,
    y_value: float,
    z_value: float,
    w_value: float,
) -> tuple[float, float]:
    """Convert a normalized quaternion to roll and pitch."""

    sin_roll_cos_pitch = 2.0 * (
        w_value * x_value
        + y_value * z_value
    )

    cos_roll_cos_pitch = 1.0 - 2.0 * (
        x_value * x_value
        + y_value * y_value
    )

    roll = math.atan2(
        sin_roll_cos_pitch,
        cos_roll_cos_pitch,
    )

    sin_pitch = 2.0 * (
        w_value * y_value
        - z_value * x_value
    )

    sin_pitch = max(
        -1.0,
        min(
            1.0,
            sin_pitch,
        ),
    )

    pitch = math.asin(
        sin_pitch
    )

    return roll, pitch


class InitialStandingValidator(Node):
    """Call simulator services and inspect the F/T-independent state path."""

    def __init__(self) -> None:
        super().__init__(
            'initial_standing_reset_validator'
        )

        qos = QoSProfile(
            depth=100,
            reliability=ReliabilityPolicy.RELIABLE,
        )

        # Cached state values for the validation pipeline.
        # These are updated asynchronously by ROS2 subscriptions.
        self.latest_imu: Optional[Imu] = None
        self.latest_support: Optional[
            SupportPolygonState
        ] = None
        self.latest_stability: Optional[
            StabilityState
        ] = None
        self.latest_gated: Optional[
            GatedStandingBalanceCommand
        ] = None

        # Subscribe to essential state topics only; this tool deliberately
        # avoids creating any control publishers or sending commands.
        self.imu_subscription = self.create_subscription(
            Imu,
            '/pelvis_imu_broadcaster/imu',
            self.imu_callback,
            qos,
        )

        self.support_subscription = self.create_subscription(
            SupportPolygonState,
            '/humanoid/state/support_polygon',
            self.support_callback,
            qos,
        )

        self.stability_subscription = self.create_subscription(
            StabilityState,
            '/humanoid/state/dynamic_stability',
            self.stability_callback,
            qos,
        )

        self.gated_subscription = self.create_subscription(
            GatedStandingBalanceCommand,
            '/humanoid/control/standing_balance_gated',
            self.gated_callback,
            qos,
        )

        # Service clients for controlling simulation state and resetting
        # the world. These are used only for read-only validation of the
        # standing pose after a paused reset.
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

        self.arm_client = self.create_client(
            SetBool,
            '/standing_command_gate/set_armed',
        )

        self.trigger_clients = {
            service_name: self.create_client(
                Trigger,
                service_name,
            )
            for service_name in [
                '/contact_state_estimator/reset',
                '/kinematic_com_estimator/reset',
                '/support_polygon_estimator/reset',
                '/dynamic_stability_estimator/reset',
                '/standing_reference_generator/reset',
                '/standing_balance_controller/reset',
                '/standing_command_gate/reset',
            ]
        }

    def imu_callback(
        self,
        message: Imu,
    ) -> None:
        """Store the latest raw pelvis IMU message."""

        self.latest_imu = message

    def support_callback(
        self,
        message: SupportPolygonState,
    ) -> None:
        """Store the latest support polygon."""

        self.latest_support = message

    def stability_callback(
        self,
        message: StabilityState,
    ) -> None:
        """Store the latest dynamic-stability state."""

        self.latest_stability = message

    def gated_callback(
        self,
        message: GatedStandingBalanceCommand,
    ) -> None:
        """Store the latest safety-gate output."""

        self.latest_gated = message

    def wait_for_service(
        self,
        client,
        service_name: str,
        timeout_sec: float = 5.0,
    ) -> bool:
        """Wait for one required service without closing the shell."""

        deadline = (
            time.monotonic()
            + timeout_sec
        )

        while time.monotonic() < deadline:
            if client.wait_for_service(
                timeout_sec=0.2
            ):
                return True

        # If the service does not appear within the timeout window, report
        # the unavailability and avoid hanging indefinitely.
        print(
            'STOP: Required service is unavailable: '
            f'{service_name}'
        )

        return False

    def call_service(
        self,
        client,
        request,
        service_name: str,
        timeout_sec: float = 5.0,
    ):
        """Synchronously call a ROS2 service and return the response.

        The helper waits for the service to become available, invokes it,
        and then spins until the future completes or the timeout is reached.
        """

        if not self.wait_for_service(
            client,
            service_name,
            timeout_sec,
        ):
            return None

        future = client.call_async(
            request
        )

        rclpy.spin_until_future_complete(
            self,
            future,
            timeout_sec=timeout_sec,
        )

        if not future.done():
            print(
                'STOP: Service call timed out: '
                f'{service_name}'
            )
            return None

        try:
            response = future.result()
        except Exception as exception:
            print(
                'STOP: Service call failed: '
                f'{service_name}: '
                f'{type(exception).__name__}: {exception}'
            )
            return None

        return response

    def spin_for(
        self,
        duration_sec: float,
    ) -> None:
        """Process callbacks for a wall-clock duration."""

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
        """Require fresh post-reset observations."""

        self.latest_imu = None
        self.latest_support = None
        self.latest_stability = None
        self.latest_gated = None

    def reset_optional_estimators(self) -> None:
        """Clear histories in the downstream standing-state chain."""

        for (
            service_name,
            client,
        ) in self.trigger_clients.items():
            if not client.wait_for_service(
                timeout_sec=0.5
            ):
                print(
                    'WARNING: Optional reset service '
                    f'is unavailable: {service_name}'
                )
                continue

            response = self.call_service(
                client,
                Trigger.Request(),
                service_name,
                timeout_sec=3.0,
            )

            if response is None:
                continue

            print(
                f'Reset {service_name}: '
                f'success={response.success}, '
                f'message={response.message!r}'
            )

    def observations_are_available(self) -> bool:
        """Return True when every required message has arrived."""

        return all(
            [
                self.latest_imu is not None,
                self.latest_support is not None,
                self.latest_stability is not None,
                self.latest_gated is not None,
            ]
        )

    def observations_are_valid(self) -> bool:
        """Return True when the post-reset derived-state chain is ready."""

        if not self.observations_are_available():
            return False

        assert self.latest_support is not None
        assert self.latest_stability is not None
        assert self.latest_gated is not None

        support_ready = bool(
            self.latest_support.estimate_valid
            and self.latest_support.polygon_valid
            and self.latest_support.synchronized_inputs
        )

        stability_ready = bool(
            self.latest_stability.estimate_valid
            and self.latest_stability.frames_consistent
            and self.latest_stability.synchronized_inputs
            and self.latest_stability.polygon_convex
        )

        gate_ready = bool(
            self.latest_gated.gate_state
            == GatedStandingBalanceCommand.STATE_DISARMED
            and not self.latest_gated.arm_requested
            and not self.latest_gated.gate_active
            and self.latest_gated.output_zeroed
            and not self.latest_gated.command_valid
        )

        return bool(
            support_ready
            and stability_ready
            and gate_ready
        )

    def run(
        self,
        keyframe_name: str,
    ) -> bool:
        """Perform the complete paused reset and acceptance test."""

        all_passed = True

        # ----------------------------------------------------------
        # Explicitly disarm the high-level command gate.
        # This ensures the standing controller cannot accidentally engage
        # while we perform a paused reset and validation.
        # ----------------------------------------------------------
        disarm_request = SetBool.Request()
        disarm_request.data = False

        disarm_response = self.call_service(
            self.arm_client,
            disarm_request,
            '/standing_command_gate/set_armed',
        )

        if (
            disarm_response is None
            or not disarm_response.success
        ):
            print(
                'STOP: Could not disarm the standing '
                'command gate.'
            )
            all_passed = False
        else:
            print(
                'PASS: Standing command gate disarmed: '
                f'{disarm_response.message}'
            )

        # ----------------------------------------------------------
        # Pause MuJoCo before changing world state.
        # The simulator is intentionally left paused for the entire audit.
        # ----------------------------------------------------------
        pause_request = SetPause.Request()
        pause_request.paused = True

        pause_response = self.call_service(
            self.pause_client,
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
            all_passed = False
        else:
            print(
                'PASS: MuJoCo paused: '
                f'{pause_response.message}'
            )

        if not all_passed:
            return False

        # ----------------------------------------------------------
        # Reset to startup qpos0 or a named upright keyframe.
        # ----------------------------------------------------------
        reset_request = ResetWorld.Request()
        reset_request.keyframe = keyframe_name

        reset_response = self.call_service(
            self.reset_world_client,
            reset_request,
            '/mujoco_ros2_control_node/reset_world',
        )

        if (
            reset_response is None
            or not reset_response.success
        ):
            print(
                'STOP: MuJoCo world reset failed.'
            )
            return False

        reset_label = (
            '<startup>'
            if not keyframe_name
            else keyframe_name
        )

        print(
            'PASS: MuJoCo reset completed using '
            f'{reset_label}: {reset_response.message}'
        )

        self.reset_optional_estimators()

        # Process queued pre-reset and reset-transition messages before
        # requiring fresh deterministic-step observations.
        self.spin_for(
            0.50
        )

        # Clear the cached observations to ensure subsequent state validity
        # checks are based only on post-reset simulation steps.
        self.clear_observations()

        # ----------------------------------------------------------
        # Advance only enough physics steps to refresh all state nodes.
        # The simulator remains paused after deterministic stepping.
        # ----------------------------------------------------------
        total_steps = 0

        while (
            total_steps < MAXIMUM_TOTAL_STEP_COUNT
            and not self.observations_are_valid()
        ):
            step_request = StepSimulation.Request()
            step_request.steps = STEPS_PER_BATCH

            # Advance the paused simulator in short deterministic batches.
            # This is intended to refresh state estimators without allowing
            # long uncontrolled dynamics to develop.
            step_response = self.call_service(
                self.step_client,
                step_request,
                '/mujoco_ros2_control_node/step_simulation',
            )

            if (
                step_response is None
                or not step_response.success
            ):
                print(
                    'STOP: Deterministic simulation '
                    'step failed.'
                )
                return False

            total_steps += STEPS_PER_BATCH

            self.spin_for(
                0.10
            )

        print(
            'Deterministic steps used: '
            f'{total_steps}'
        )

        if not self.observations_are_available():
            print(
                'STOP: Required post-reset state messages '
                'did not arrive.'
            )
            return False

        if not self.observations_are_valid():
            print(
                'STOP: The post-reset estimator chain did not '
                'become valid within the deterministic-step limit.'
            )

            if self.latest_support is not None:
                print(
                    'Latest support status: '
                    f'{self.latest_support.status_message}'
                )

            if self.latest_stability is not None:
                print(
                    'Latest stability status: '
                    f'{self.latest_stability.status_message}'
                )

            print(
                'Keep MuJoCo paused. Do not enable a '
                'low-level controller.'
            )

            return False

        assert self.latest_imu is not None
        assert self.latest_support is not None
        assert self.latest_stability is not None
        assert self.latest_gated is not None

        # ----------------------------------------------------------
        # Pelvis orientation.
        # Verify that the IMU reports an upright pelvis after reset.
        # ----------------------------------------------------------
        orientation = self.latest_imu.orientation

        quaternion_values = [
            float(orientation.x),
            float(orientation.y),
            float(orientation.z),
            float(orientation.w),
        ]

        quaternion_norm = math.sqrt(
            sum(
                value * value
                for value in quaternion_values
            )
        )

        imu_finite = all(
            math.isfinite(value)
            for value in quaternion_values
        )

        quaternion_valid = bool(
            imu_finite
            and abs(quaternion_norm - 1.0)
            <= 1.0e-3
        )

        if quaternion_valid:
            roll, pitch = quaternion_to_roll_pitch(
                orientation.x,
                orientation.y,
                orientation.z,
                orientation.w,
            )
        else:
            roll = math.nan
            pitch = math.nan

        pelvis_upright = bool(
            quaternion_valid
            and abs(roll)
            <= MAXIMUM_ABSOLUTE_ROLL_RAD
            and abs(pitch)
            <= MAXIMUM_ABSOLUTE_PITCH_RAD
        )

        print()
        print('Post-reset static geometry')
        print('=' * 72)
        print(
            'Pelvis roll:             '
            f'{math.degrees(roll):.3f} deg'
        )
        print(
            'Pelvis pitch:            '
            f'{math.degrees(pitch):.3f} deg'
        )
        print(
            'IMU quaternion norm:     '
            f'{quaternion_norm:.9f}'
        )

        if pelvis_upright:
            print(
                'PASS: Pelvis orientation is upright.'
            )
        else:
            print(
                'STOP: Pelvis orientation is not upright.'
            )
            all_passed = False

        # ----------------------------------------------------------
        # Support-polygon validity.
        # Check for a valid double-support stance and a reliable support map.
        # ----------------------------------------------------------
        support = self.latest_support

        double_support_valid = bool(
            support.estimate_valid
            and support.polygon_valid
            and support.synchronized_inputs
            and support.support_mode
            == SupportPolygonState.SUPPORT_DOUBLE
            and support.left_contact
            and support.right_contact
        )

        print(
            'Support mode:            '
            f'{support.support_mode}'
        )
        print(
            'Support polygon area:    '
            f'{support.area_m2:.6f} m^2'
        )
        print(
            'Support status:          '
            f'{support.status_message}'
        )

        if double_support_valid:
            print(
                'PASS: Valid double-support polygon.'
            )
        else:
            print(
                'STOP: Support polygon is not valid '
                'double support.'
            )
            all_passed = False

        # ----------------------------------------------------------
        # COM/support static-stability relationship.
        # Validate that the center of mass projection is inside the support
        # polygon with a positive static margin.
        # ----------------------------------------------------------
        stability = self.latest_stability

        static_geometry_valid = bool(
            stability.estimate_valid
            and stability.frames_consistent
            and stability.synchronized_inputs
            and stability.polygon_convex
            and stability.com_inside_support
            and math.isfinite(
                stability.static_margin_m
            )
            and stability.static_margin_m
            >= MINIMUM_STATIC_MARGIN_M
        )

        print(
            'COM projection:          '
            f'({stability.com_projection.x:.6f}, '
            f'{stability.com_projection.y:.6f}) m'
        )
        print(
            'Static margin:           '
            f'{stability.static_margin_m:.6f} m'
        )
        print(
            'COM inside support:      '
            f'{stability.com_inside_support}'
        )
        print(
            'Stability status:        '
            f'{stability.status_message}'
        )

        if static_geometry_valid:
            print(
                'PASS: COM projection is safely inside '
                'the support polygon.'
            )
        else:
            print(
                'STOP: Static COM/support geometry is '
                'not acceptable.'
            )
            all_passed = False

        # ----------------------------------------------------------
        # Safety-gate state.
        # Ensure the standing command gate remains disarmed and output is zero.
        # ----------------------------------------------------------
        gated = self.latest_gated

        gated_magnitude = math.hypot(
            gated.gated_com_acceleration.x,
            gated.gated_com_acceleration.y,
        )

        gate_safe = bool(
            gated.gate_state
            == GatedStandingBalanceCommand.STATE_DISARMED
            and not gated.arm_requested
            and not gated.gate_active
            and gated.output_zeroed
            and not gated.command_valid
            and math.isfinite(gated_magnitude)
            and gated_magnitude <= 1.0e-9
        )

        print(
            'Gate state:              '
            f'{gated.gate_state}'
        )
        print(
            'Gate active:             '
            f'{gated.gate_active}'
        )
        print(
            'Gated acceleration:      '
            f'{gated_magnitude:.9f} m/s^2'
        )
        print(
            'Gate status:             '
            f'{gated.status_message}'
        )

        if gate_safe:
            print(
                'PASS: Standing command gate remains '
                'DISARMED with exact zero output.'
            )
        else:
            print(
                'STOP: Standing command gate is not '
                'in the required safe state.'
            )
            all_passed = False

        # ----------------------------------------------------------
        # Enforce the final paused state even if validation failed.
        # The audit should leave the simulator paused under all outcomes.
        # ----------------------------------------------------------
        final_pause_request = SetPause.Request()
        final_pause_request.paused = True

        final_pause_response = self.call_service(
            self.pause_client,
            final_pause_request,
            '/mujoco_ros2_control_node/set_pause',
        )

        if (
            final_pause_response is None
            or not final_pause_response.success
        ):
            print(
                'STOP: Could not confirm final '
                'paused simulator state.'
            )
            all_passed = False
        else:
            print(
                'PASS: MuJoCo remains paused.'
            )

        print('=' * 72)

        if all_passed:
            print(
                'PASS: Section 05-06.16 initial upright '
                'reset and static-geometry validation '
                'completed successfully.'
            )
        else:
            print(
                'STOP: Section 05-06.16 validation '
                'has one or more failures. '
                'Keep MuJoCo paused.'
            )

        return all_passed


def main() -> None:
    """Parse arguments and run the validator."""

    parser = argparse.ArgumentParser()

    parser.add_argument(
        '--keyframe',
        default='',
        help=(
            'Named MuJoCo keyframe. Leave empty to use '
            'the startup qpos0.'
        ),
    )

    arguments = parser.parse_args()

    rclpy.init()

    node = InitialStandingValidator()

    try:
        passed = node.run(
            arguments.keyframe
        )
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()

    if not passed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
