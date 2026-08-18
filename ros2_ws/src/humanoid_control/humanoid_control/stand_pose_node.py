#!/usr/bin/env python3

import rclpy
from rclpy.node import Node

from humanoid_control_msgs.msg import JointImpedanceCommand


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

    # Fixed impedance gains.
    # The standing node does not calculate control effort.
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

        self.declare_parameter(
            'command_topic',
            '/humanoid/control/joint_impedance_candidate',
        )

        self.declare_parameter(
            'publish_rate_hz',
            20.0,
        )

        command_topic = (
            self.get_parameter('command_topic')
            .get_parameter_value()
            .string_value
        )

        publish_rate_hz = (
            self.get_parameter('publish_rate_hz')
            .get_parameter_value()
            .double_value
        )

        if publish_rate_hz <= 0.0:
            raise RuntimeError('publish_rate_hz must be greater than zero')

        self.publisher = self.create_publisher(
            JointImpedanceCommand,
            command_topic,
            10,
        )

        self.sequence = 0

        self.timer = self.create_timer(
            1.0 / publish_rate_hz,
            self.publish_standing_reference,
        )

        self.get_logger().info(
            'Simple standing-reference publisher started: '
            '23 actuated joints, q_des=nominal standing, '
            'qdot_des=0, tau_ff=0, fixed Kp/Kd.'
        )

    def publish_standing_reference(self):
        message = JointImpedanceCommand()

        message.header.stamp = self.get_clock().now().to_msg()

        self.sequence += 1
        message.sequence = self.sequence

        message.joint_names = list(self.JOINT_NAMES)
        message.desired_position = list(self.DESIRED_POSITION)
        message.desired_velocity = list(self.DESIRED_VELOCITY)
        message.feedforward_torque = list(self.FEEDFORWARD_TORQUE)

        message.kp = list(self.KP)
        message.kd = list(self.KD)

        message.enabled = [True] * len(self.JOINT_NAMES)

        self.publisher.publish(message)


def main(args=None):
    rclpy.init(args=args)

    node = StandPoseNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
