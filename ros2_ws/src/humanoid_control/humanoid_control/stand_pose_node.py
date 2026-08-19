#!/usr/bin/env python3

import json

import rclpy
from rclpy.node import Node
from rclpy.clock import Clock, ClockType

from humanoid_control_msgs.msg import JointImpedanceCommand
from std_srvs.srv import Trigger


class StandPoseNode(Node):

    JOINT_NAMES = [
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

    # Controller-coordinate nominal standing pose.
    # Validated by generate_nominal_standing_pose.py.
    DESIRED_POSITION = [0.0] * 23

    DESIRED_VELOCITY = [0.0] * 23

    # First standing baseline:
    # no gravity/WBC feedforward yet.
    FEEDFORWARD_TORQUE = [0.0] * 23

    # Fixed standing impedance gains.
    #
    # stand_pose_node does not calculate actuator effort.
    # The downstream impedance servo calculates:
    #
    # tau =
    #     Kp * (q_des - q)
    #   + Kd * (qdot_des - qdot)
    #   + tau_ff
    #
    KP = [
        400.0, 400.0, 400.0, 500.0, 400.0, 400.0,
        400.0, 400.0, 400.0, 500.0, 400.0, 400.0,
        140.0,
        35.0, 35.0,
        90.0, 90.0, 90.0, 70.0,
        90.0, 90.0, 90.0, 70.0,
    ]

    KD = [
        32.0, 32.0, 32.0, 40.0, 32.0, 32.0,
        32.0, 32.0, 32.0, 40.0, 32.0, 32.0,
        12.0,
        3.0, 3.0,
        8.0, 8.0, 8.0, 7.0,
        8.0, 8.0, 8.0, 7.0,
    ]

    def __init__(self):
        super().__init__('stand_pose_node')

        # ------------------------------------------------------------
        # Parameters
        # ------------------------------------------------------------

        self.declare_parameter(
            'command_topic',
            '/humanoid/control/joint_impedance_candidate',
        )

        self.declare_parameter(
            'publish_rate_hz',
            20.0,
        )

        self.declare_parameter(
            'start_enabled',
            False,
        )

        self.command_topic = (
            self.get_parameter('command_topic')
            .get_parameter_value()
            .string_value
        )

        self.publish_rate_hz = (
            self.get_parameter('publish_rate_hz')
            .get_parameter_value()
            .double_value
        )

        self.enabled = (
            self.get_parameter('start_enabled')
            .get_parameter_value()
            .bool_value
        )

        if self.publish_rate_hz <= 0.0:
            raise RuntimeError(
                'publish_rate_hz must be greater than zero'
            )

        # ------------------------------------------------------------
        # Static contract validation
        # ------------------------------------------------------------

        joint_count = len(self.JOINT_NAMES)

        arrays = {
            'DESIRED_POSITION': self.DESIRED_POSITION,
            'DESIRED_VELOCITY': self.DESIRED_VELOCITY,
            'FEEDFORWARD_TORQUE': self.FEEDFORWARD_TORQUE,
            'KP': self.KP,
            'KD': self.KD,
        }

        for name, values in arrays.items():
            if len(values) != joint_count:
                raise RuntimeError(
                    f'{name} contains {len(values)} entries, '
                    f'but {joint_count} joints are configured'
                )

        # ------------------------------------------------------------
        # Publisher
        # ------------------------------------------------------------

        self.publisher = self.create_publisher(
            JointImpedanceCommand,
            self.command_topic,
            10,
        )

        # ------------------------------------------------------------
        # Runtime state
        # ------------------------------------------------------------

        self.sequence = 0
        self.command_count = 0
        self.enabled_command_count = 0
        self.disabled_command_count = 0

        # ------------------------------------------------------------
        # Services
        #
        # ~/enable:
        # /stand_pose_node/enable
        #
        # ~/disable:
        # /stand_pose_node/disable
        #
        # ~/get_status:
        # /stand_pose_node/get_status
        # ------------------------------------------------------------

        self.enable_service = self.create_service(
            Trigger,
            '~/enable',
            self.on_enable,
        )

        self.disable_service = self.create_service(
            Trigger,
            '~/disable',
            self.on_disable,
        )

        self.status_service = self.create_service(
            Trigger,
            '~/get_status',
            self.on_get_status,
        )

        # ------------------------------------------------------------
        # Steady-time publication clock
        # ------------------------------------------------------------
        #
        # IMPORTANT:
        #
        # The node may run with:
        #
        #     use_sim_time = true
        #
        # In that case self.get_clock() follows /clock.
        #
        # If MuJoCo is paused, /clock stops. A normal ROS-time timer
        # would therefore stop publishing commands.
        #
        # The publication scheduler must NOT stop merely because
        # simulation time is paused, so use a STEADY_TIME clock for
        # the timer.
        #
        # Message header timestamps still use self.get_clock(), below,
        # so they remain in the normal ROS/simulation-time domain.
        # ------------------------------------------------------------

        self.steady_clock = Clock(
            clock_type=ClockType.STEADY_TIME
        )

        # ------------------------------------------------------------
        # Publishing timer
        # ------------------------------------------------------------

        self.timer = self.create_timer(
            1.0 / self.publish_rate_hz,
            self.publish_standing_reference,
            clock=self.steady_clock,
        )

        # Publish one deterministic command immediately.
        #
        # Normally this is disabled because:
        #
        #     start_enabled = false
        #
        self.publish_standing_reference()

        self.get_logger().info(
            'Standing-reference publisher started: '
            f'{joint_count} actuated joints, '
            f'topic={self.command_topic}, '
            f'rate={self.publish_rate_hz:.1f} Hz, '
            f'enabled={self.enabled}, '
            'timer_clock=STEADY_TIME.'
        )

        self.get_logger().info(
            'Standing reference definition: '
            'q_des=nominal standing, '
            'qdot_des=0, '
            'tau_ff=0, '
            'fixed Kp/Kd.'
        )

    # ================================================================
    # Service callbacks
    # ================================================================

    def on_enable(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:

        del request

        if self.enabled:
            response.success = True
            response.message = (
                'stand_pose_node is already enabled.'
            )
            return response

        self.enabled = True

        # Publish immediately so that the safety gate does not have to
        # wait for the next 20-Hz timer period.
        self.publish_standing_reference()

        self.get_logger().info(
            'Standing reference ENABLED.'
        )

        response.success = True
        response.message = (
            'stand_pose_node enabled.'
        )

        return response

    def on_disable(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:

        del request

        if not self.enabled:
            response.success = True
            response.message = (
                'stand_pose_node is already disabled.'
            )
            return response

        self.enabled = False

        # Immediately overwrite the previous enabled reference with
        # a disabled command instead of waiting for the next timer.
        self.publish_standing_reference()

        self.get_logger().info(
            'Standing reference DISABLED.'
        )

        response.success = True
        response.message = (
            'stand_pose_node disabled.'
        )

        return response

    def on_get_status(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:

        del request

        status = {
            'node': self.get_fully_qualified_name(),
            'enabled': self.enabled,
            'command_topic': self.command_topic,
            'publish_rate_hz': self.publish_rate_hz,
            'timer_clock': 'STEADY_TIME',
            'header_clock': 'ROS_TIME',
            'joint_count': len(self.JOINT_NAMES),
            'sequence': self.sequence,
            'command_count': self.command_count,
            'enabled_command_count': (
                self.enabled_command_count
            ),
            'disabled_command_count': (
                self.disabled_command_count
            ),
        }

        response.success = True
        response.message = json.dumps(
            status,
            sort_keys=True,
            separators=(',', ':'),
        )

        return response

    # ================================================================
    # Command publication
    # ================================================================

    def publish_standing_reference(self):
        message = JointImpedanceCommand()

        # IMPORTANT:
        #
        # Scheduling uses STEADY_TIME, but the command timestamp stays
        # in the node's normal ROS clock domain.
        #
        # With use_sim_time=true this means:
        #
        #     header.stamp -> /clock
        #
        # If MuJoCo is paused, successive commands may intentionally
        # have the same simulation timestamp while still being
        # published continuously at 20 Hz in steady time.
        #
        message.header.stamp = (
            self.get_clock()
            .now()
            .to_msg()
        )

        self.sequence += 1
        self.command_count += 1

        message.sequence = self.sequence

        message.joint_names = list(
            self.JOINT_NAMES
        )

        # ------------------------------------------------------------
        # ENABLED
        #
        # Publish nominal standing impedance reference.
        # ------------------------------------------------------------

        if self.enabled:

            message.desired_position = list(
                self.DESIRED_POSITION
            )

            message.desired_velocity = list(
                self.DESIRED_VELOCITY
            )

            message.feedforward_torque = list(
                self.FEEDFORWARD_TORQUE
            )

            message.kp = list(
                self.KP
            )

            message.kd = list(
                self.KD
            )

            message.enabled = [
                True
            ] * len(self.JOINT_NAMES)

            self.enabled_command_count += 1

        # ------------------------------------------------------------
        # DISABLED
        #
        # Continue publishing a fresh, structurally valid command,
        # but explicitly request no impedance control.
        # ------------------------------------------------------------

        else:

            joint_count = len(
                self.JOINT_NAMES
            )

            message.desired_position = [
                0.0
            ] * joint_count

            message.desired_velocity = [
                0.0
            ] * joint_count

            message.feedforward_torque = [
                0.0
            ] * joint_count

            message.kp = [
                0.0
            ] * joint_count

            message.kd = [
                0.0
            ] * joint_count

            message.enabled = [
                False
            ] * joint_count

            self.disabled_command_count += 1

        self.publisher.publish(
            message
        )


def main(args=None):
    rclpy.init(args=args)

    node = StandPoseNode()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:

        # Best-effort final disabled command.
        #
        # The command safety gate remains the authoritative
        # fail-closed boundary.
        try:
            node.enabled = False
            node.publish_standing_reference()
        except Exception:
            pass

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
