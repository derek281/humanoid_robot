#!/usr/bin/env python3

from __future__ import annotations

import math
import subprocess
import time
from typing import Optional

import rclpy
from rcl_interfaces.srv import GetParameters
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_srvs.srv import Trigger

from humanoid_control_msgs.msg import JointImpedanceCommand
from mujoco_ros2_control_msgs.srv import ResetWorld, SetPause, StepSimulation


CONTROLLED_JOINTS = [
    'left_hip_pitch_joint',
    'left_hip_roll_joint',
    'left_hip_yaw_joint',
    'left_knee_joint',
    'left_ankle_pitch_joint',
    'left_ankle_roll_joint',
    'right_hip_pitch_joint',
    'right_hip_roll_joint',
    'right_hip_yaw_joint',
    'right_knee_joint',
    'right_ankle_pitch_joint',
    'right_ankle_roll_joint',
    'waist_yaw_joint',
    'neck_yaw_joint',
    'neck_pitch_joint',
    'right_shoulder_pitch_joint',
    'right_shoulder_roll_joint',
    'right_shoulder_yaw_joint',
    'right_elbow_joint',
    'left_shoulder_pitch_joint',
    'left_shoulder_roll_joint',
    'left_shoulder_yaw_joint',
    'left_elbow_joint',
]


class StandingStartupBootstrap(Node):
    """
    MuJoCo-only constant-reference startup.

    IMPORTANT:
      This version has NO command-safety authorization dependency.
      It never calls:
        /humanoid/safety/set_command_authorization
        /humanoid/safety/set_force_command_authorization
        /humanoid/safety/reset_faults

    Expected simulation topology:
      stand_pose_node
        -> /humanoid/control/joint_impedance_candidate
        -> command_safety_gate_node in SIMULATION AUTO-PASSTHROUGH mode
        -> /humanoid/control/joint_impedance_safe
        -> mujoco_joint_impedance_servo_node
        -> /safe_effort_controller/commands
        -> safe_effort_controller

    The command gate may remain in the topology for interface consistency
    and diagnostics, but simulation auto-passthrough must not require
    authorization or fresh safety-supervisor inputs.

    Startup sequence:
      1. Verify stand_pose_node is sole candidate publisher.
      2. Verify stand_pose_node use_sim_time=true.
      3. Pause MuJoCo.
      4. Deactivate safe_effort_controller.
      5. Reset world.
      6. Step exactly once.
      7. Verify all 23 controlled joint positions are near zero.
      8. Activate safe_effort_controller.
      9. Enable stand_pose_node.
     10. Verify /joint_impedance_safe contains enabled nonzero impedance.
     11. Resume MuJoCo.

    On failure:
      MuJoCo remains paused and safe_effort_controller is deactivated.
    """

    def __init__(self) -> None:
        super().__init__('standing_startup_bootstrap')

        self.declare_parameter(
            'candidate_topic',
            '/humanoid/control/joint_impedance_candidate',
        )
        self.declare_parameter(
            'safe_topic',
            '/humanoid/control/joint_impedance_safe',
        )
        self.declare_parameter(
            'joint_state_topic',
            '/joint_states',
        )

        self.declare_parameter(
            'stand_enable_service',
            '/stand_pose_node/enable',
        )
        self.declare_parameter(
            'stand_get_parameters_service',
            '/stand_pose_node/get_parameters',
        )

        self.declare_parameter(
            'pause_service',
            '/mujoco_ros2_control_node/set_pause',
        )
        self.declare_parameter(
            'reset_service',
            '/mujoco_ros2_control_node/reset_world',
        )
        self.declare_parameter(
            'step_service',
            '/mujoco_ros2_control_node/step_simulation',
        )

        self.declare_parameter(
            'controller_manager',
            '/controller_manager',
        )
        self.declare_parameter(
            'effort_controller',
            'safe_effort_controller',
        )

        self.declare_parameter(
            'nominal_position_tolerance_rad',
            0.05,
        )
        self.declare_parameter(
            'joint_state_wait_sec',
            2.0,
        )
        self.declare_parameter(
            'safe_verify_wait_sec',
            3.0,
        )
        self.declare_parameter(
            'service_timeout_sec',
            2.0,
        )
        self.declare_parameter(
            'controller_cli_timeout_sec',
            8.0,
        )
        self.declare_parameter(
            'graph_discovery_timeout_sec',
            2.0,
        )

        self.candidate_topic = str(
            self.get_parameter('candidate_topic').value
        )
        self.safe_topic = str(
            self.get_parameter('safe_topic').value
        )
        self.joint_state_topic = str(
            self.get_parameter('joint_state_topic').value
        )

        self.controller_manager = str(
            self.get_parameter('controller_manager').value
        )
        self.effort_controller = str(
            self.get_parameter('effort_controller').value
        )

        self.nominal_position_tolerance_rad = float(
            self.get_parameter(
                'nominal_position_tolerance_rad'
            ).value
        )
        self.joint_state_wait_sec = float(
            self.get_parameter('joint_state_wait_sec').value
        )
        self.safe_verify_wait_sec = float(
            self.get_parameter('safe_verify_wait_sec').value
        )
        self.service_timeout_sec = float(
            self.get_parameter('service_timeout_sec').value
        )
        self.controller_cli_timeout_sec = float(
            self.get_parameter('controller_cli_timeout_sec').value
        )
        self.graph_discovery_timeout_sec = float(
            self.get_parameter(
                'graph_discovery_timeout_sec'
            ).value
        )

        self.latest_joint_state: Optional[JointState] = None
        self.latest_safe: Optional[JointImpedanceCommand] = None
        self.joint_state_generation = 0

        self.create_subscription(
            JointState,
            self.joint_state_topic,
            self._on_joint_state,
            50,
        )

        self.create_subscription(
            JointImpedanceCommand,
            self.safe_topic,
            self._on_safe_command,
            20,
        )

        self.stand_enable_client = self.create_client(
            Trigger,
            str(
                self.get_parameter(
                    'stand_enable_service'
                ).value
            ),
        )

        self.stand_parameter_client = self.create_client(
            GetParameters,
            str(
                self.get_parameter(
                    'stand_get_parameters_service'
                ).value
            ),
        )

        self.pause_client = self.create_client(
            SetPause,
            str(self.get_parameter('pause_service').value),
        )

        self.reset_client = self.create_client(
            ResetWorld,
            str(self.get_parameter('reset_service').value),
        )

        self.step_client = self.create_client(
            StepSimulation,
            str(self.get_parameter('step_service').value),
        )

    def _on_joint_state(self, message: JointState) -> None:
        self.latest_joint_state = message
        self.joint_state_generation += 1

    def _on_safe_command(
        self,
        message: JointImpedanceCommand,
    ) -> None:
        self.latest_safe = message

    def _call(self, client, request, label: str):
        if not client.wait_for_service(
            timeout_sec=self.service_timeout_sec
        ):
            self.get_logger().error(
                f'BLOCKED: service unavailable: {label}'
            )
            return None

        future = client.call_async(request)
        deadline = (
            time.monotonic()
            + self.service_timeout_sec
        )

        while (
            rclpy.ok()
            and not future.done()
            and time.monotonic() < deadline
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.01,
            )

        if not future.done():
            self.get_logger().error(
                f'BLOCKED: service timeout: {label}'
            )
            return None

        try:
            return future.result()
        except Exception as error:
            self.get_logger().error(
                f'FAIL: {label}: {error}'
            )
            return None

    def _pause(self, paused: bool) -> bool:
        request = SetPause.Request()
        request.paused = bool(paused)

        response = self._call(
            self.pause_client,
            request,
            '/mujoco_ros2_control_node/set_pause',
        )

        if response is None:
            return False

        if not bool(response.success):
            self.get_logger().error(
                'FAIL: set_pause rejected request: '
                f'{response.message}'
            )
            return False

        state = 'PAUSED' if paused else 'RESUMED'

        self.get_logger().info(
            f'MuJoCo {state}: {response.message}'
        )
        return True

    def _reset_world(self) -> bool:
        request = ResetWorld.Request()
        request.keyframe = ''

        response = self._call(
            self.reset_client,
            request,
            '/mujoco_ros2_control_node/reset_world',
        )

        if response is None:
            return False

        if not bool(response.success):
            self.get_logger().error(
                'FAIL: reset_world: '
                f'{response.message}'
            )
            return False

        self.get_logger().info(
            f'MuJoCo reset PASS: {response.message}'
        )
        return True

    def _step(self, steps: int) -> bool:
        request = StepSimulation.Request()
        request.steps = int(steps)

        response = self._call(
            self.step_client,
            request,
            '/mujoco_ros2_control_node/step_simulation',
        )

        if response is None:
            return False

        if not bool(response.success):
            self.get_logger().error(
                'FAIL: step_simulation: '
                f'{response.message}'
            )
            return False

        return True

    def _enable_stand_pose(self) -> bool:
        response = self._call(
            self.stand_enable_client,
            Trigger.Request(),
            '/stand_pose_node/enable',
        )

        if response is None:
            return False

        if not bool(response.success):
            self.get_logger().error(
                'FAIL: stand_pose_node enable: '
                f'{response.message}'
            )
            return False

        self.get_logger().info(
            f'stand_pose_node enabled: {response.message}'
        )
        return True

    def _stand_pose_uses_sim_time(
        self,
    ) -> Optional[bool]:
        request = GetParameters.Request()
        request.names = ['use_sim_time']

        response = self._call(
            self.stand_parameter_client,
            request,
            '/stand_pose_node/get_parameters',
        )

        if response is None:
            return None

        if len(response.values) != 1:
            return None

        return bool(
            response.values[0].bool_value
        )

    def _candidate_topology_ok(self) -> bool:
        deadline = (
            time.monotonic()
            + self.graph_discovery_timeout_sec
        )

        last_names: list[str] = []

        while (
            rclpy.ok()
            and time.monotonic() < deadline
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.05,
            )

            publishers = (
                self.get_publishers_info_by_topic(
                    self.candidate_topic
                )
            )

            names: list[str] = []
            unresolved = False

            for info in publishers:
                node_name = str(info.node_name)
                namespace = str(info.node_namespace)

                if (
                    not node_name
                    or node_name == '_NODE_NAME_UNKNOWN_'
                    or namespace == '_NODE_NAMESPACE_UNKNOWN_'
                ):
                    unresolved = True

                full_name = (
                    f'{namespace.rstrip("/")}/{node_name}'
                ).replace('//', '/')

                names.append(full_name)

            last_names = names

            if len(publishers) == 0:
                continue

            if len(publishers) > 1:
                self.get_logger().error(
                    'BLOCKED: candidate publisher count '
                    f'is {len(publishers)}, expected 1: '
                    + ', '.join(names)
                )
                return False

            if unresolved:
                continue

            if publishers[0].node_name != 'stand_pose_node':
                self.get_logger().error(
                    'BLOCKED: sole candidate publisher '
                    'is not stand_pose_node: '
                    + names[0]
                )
                return False

            self.get_logger().info(
                'Candidate publisher topology PASS: '
                + names[0]
            )
            return True

        self.get_logger().error(
            'BLOCKED: candidate publisher identity '
            'did not resolve. Last publishers: '
            + (
                ', '.join(last_names)
                if last_names
                else '<none>'
            )
        )
        return False

    def _run_ros2_control(self, action: str) -> bool:
        command = [
            'ros2',
            'control',
            'switch_controllers',
            f'--{action}',
            self.effort_controller,
            '--strict',
            '-c',
            self.controller_manager,
        ]

        self.get_logger().info(
            'Controller command: '
            + ' '.join(command)
        )

        try:
            completed = subprocess.run(
                command,
                check=False,
                text=True,
                capture_output=True,
                timeout=self.controller_cli_timeout_sec,
            )
        except Exception as error:
            self.get_logger().error(
                f'FAIL: controller {action}: {error}'
            )
            return False

        output = '\n'.join(
            value.strip()
            for value in (
                completed.stdout,
                completed.stderr,
            )
            if value.strip()
        )

        if completed.returncode != 0:
            self.get_logger().error(
                f'FAIL: controller {action} returned '
                f'{completed.returncode}: {output}'
            )
            return False

        self.get_logger().info(
            f'{self.effort_controller} '
            f'{action.upper()} PASS'
            + (
                f': {output}'
                if output
                else ''
            )
        )
        return True

    def _wait_for_new_joint_state(
        self,
        generation_before_step: int,
    ) -> Optional[JointState]:
        deadline = (
            time.monotonic()
            + self.joint_state_wait_sec
        )

        while (
            rclpy.ok()
            and time.monotonic() < deadline
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.01,
            )

            if (
                self.joint_state_generation
                > generation_before_step
                and self.latest_joint_state is not None
            ):
                return self.latest_joint_state

        return None

    def _validate_nominal_joint_state(
        self,
        message: JointState,
    ) -> bool:
        if len(message.name) != len(message.position):
            self.get_logger().error(
                'BLOCKED: JointState name/position '
                'length mismatch.'
            )
            return False

        position_by_name = {
            str(name): float(position)
            for name, position in zip(
                message.name,
                message.position,
            )
        }

        missing = [
            name
            for name in CONTROLLED_JOINTS
            if name not in position_by_name
        ]

        if missing:
            self.get_logger().error(
                'BLOCKED: fresh JointState missing: '
                + ','.join(missing)
            )
            return False

        invalid: list[tuple[str, float]] = []

        for name in CONTROLLED_JOINTS:
            value = position_by_name[name]

            if (
                not math.isfinite(value)
                or abs(value)
                > self.nominal_position_tolerance_rad
            ):
                invalid.append(
                    (name, value)
                )

        if invalid:
            self.get_logger().error(
                'BLOCKED: reset state is not canonical '
                'controller-relative nominal.'
            )

            for name, value in invalid:
                self.get_logger().error(
                    f'  {name}: q={value:+.9f} rad; '
                    f'allowed |q|<='
                    f'{self.nominal_position_tolerance_rad:.3f}'
                )

            return False

        self.get_logger().info(
            'Fresh reset-state coordinate PASS: '
            'all 23 controlled joints are near zero.'
        )
        return True

    @staticmethod
    def _safe_command_enabled(
        message: Optional[JointImpedanceCommand],
    ) -> bool:
        if message is None:
            return False

        count = len(message.joint_names)

        if count != len(CONTROLLED_JOINTS):
            return False

        if len(message.enabled) != count:
            return False

        if len(message.kp) != count:
            return False

        if len(message.kd) != count:
            return False

        if not all(
            bool(value)
            for value in message.enabled
        ):
            return False

        if not any(
            float(value) > 0.0
            for value in message.kp
        ):
            return False

        if not any(
            float(value) > 0.0
            for value in message.kd
        ):
            return False

        return True

    def _fail_safe(self) -> None:
        self.get_logger().warning(
            'Applying simulation bootstrap fail-safe.'
        )

        # No authorization services exist in this workflow.
        # Remove actuation and leave physics paused.
        self._run_ros2_control('deactivate')
        self._pause(True)

    def run_bootstrap(self) -> bool:
        self.get_logger().info(
            '=== ASIMOV SIMULATION CONSTANT-STAND STARTUP BEGIN ==='
        )
        self.get_logger().info(
            'SIMULATION MODE: command-safety authorization is not used.'
        )

        if not self._candidate_topology_ok():
            self._fail_safe()
            return False

        use_sim_time = (
            self._stand_pose_uses_sim_time()
        )

        if use_sim_time is not True:
            self.get_logger().error(
                'BLOCKED: stand_pose_node must have '
                'use_sim_time=true.'
            )
            self._fail_safe()
            return False

        self.get_logger().info(
            'stand_pose_node use_sim_time=true: PASS'
        )

        if not self._pause(True):
            self._fail_safe()
            return False

        # Critical: no actuator controller during reset validation.
        if not self._run_ros2_control('deactivate'):
            self._fail_safe()
            return False

        if not self._reset_world():
            self._fail_safe()
            return False

        generation_before_step = (
            self.joint_state_generation
        )
        self.latest_joint_state = None

        if not self._step(1):
            self._fail_safe()
            return False

        fresh_state = (
            self._wait_for_new_joint_state(
                generation_before_step
            )
        )

        if fresh_state is None:
            self.get_logger().error(
                'BLOCKED: no fresh /joint_states '
                'after reset + one step.'
            )
            self._fail_safe()
            return False

        if not self._validate_nominal_joint_state(
            fresh_state
        ):
            self.get_logger().error(
                'Do not change stand_pose q_des. '
                'Repair the MuJoCo->ROS state boundary first.'
            )
            self._fail_safe()
            return False

        if not self._run_ros2_control('activate'):
            self._fail_safe()
            return False

        if not self._enable_stand_pose():
            self._fail_safe()
            return False

        # No authorization service call.
        # The simulation command gate must already be configured as
        # automatic passthrough for valid candidates.
        self.latest_safe = None

        deadline = (
            time.monotonic()
            + self.safe_verify_wait_sec
        )

        while (
            rclpy.ok()
            and time.monotonic() < deadline
        ):
            rclpy.spin_once(
                self,
                timeout_sec=0.02,
            )

            if self._safe_command_enabled(
                self.latest_safe
            ):
                break

        if not self._safe_command_enabled(
            self.latest_safe
        ):
            self.get_logger().error(
                'BLOCKED: /joint_impedance_safe is not '
                'enabled. Configure command_safety_gate_node '
                'for SIMULATION AUTO-PASSTHROUGH, or publish '
                'the candidate directly to the simulation safe '
                'interface. No authorization call was attempted.'
            )
            self._fail_safe()
            return False

        self.get_logger().info(
            'Simulation safe impedance VERIFIED: '
            '23 joints enabled with nonzero Kp/Kd.'
        )

        if not self._pause(False):
            self._fail_safe()
            return False

        self.get_logger().info(
            '=== ASIMOV SIMULATION CONSTANT-STAND STARTUP PASS ==='
        )
        self.get_logger().info(
            'No command-safety authorization service was used.'
        )

        return True


def main(args=None) -> None:
    rclpy.init(args=args)

    node = StandingStartupBootstrap()

    try:
        success = node.run_bootstrap()

        if success:
            node.get_logger().info('RESULT: PASS')
        else:
            node.get_logger().error(
                'RESULT: BLOCKED/FAIL; '
                'MuJoCo left paused and '
                'safe_effort_controller deactivated.'
            )

    except KeyboardInterrupt:
        node.get_logger().warning(
            'Interrupted by user.'
        )
        node._fail_safe()

    except Exception as error:
        node.get_logger().error(
            'Unhandled bootstrap error: '
            f'{type(error).__name__}: {error}'
        )
        node._fail_safe()

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
