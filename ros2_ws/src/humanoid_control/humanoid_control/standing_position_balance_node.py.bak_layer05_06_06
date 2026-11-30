#!/usr/bin/env python3

import json
import math
from typing import Dict, List, Optional

import rclpy
from rclpy.node import Node

from sensor_msgs.msg import JointState, Imu
from std_msgs.msg import String
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint


COMMAND_JOINTS = [
    'left_hip_yaw_joint',
    'left_hip_roll_joint',
    'left_hip_pitch_joint',
    'left_knee_joint',
    'left_ankle_pitch_joint',
    'left_ankle_roll_joint',

    'right_hip_yaw_joint',
    'right_hip_roll_joint',
    'right_hip_pitch_joint',
    'right_knee_joint',
    'right_ankle_pitch_joint',
    'right_ankle_roll_joint',

    'left_shoulder_pitch_joint',
    'left_shoulder_roll_joint',
    'left_shoulder_yaw_joint',
    'left_elbow_joint',

    'right_shoulder_pitch_joint',
    'right_shoulder_roll_joint',
    'right_shoulder_yaw_joint',
    'right_elbow_joint',

    'neck_yaw_joint',
    'neck_pitch_joint',
    'waist_yaw_joint',
]


def quaternion_to_roll_pitch(x: float, y: float, z: float, w: float):
    sinr_cosp = 2.0 * (w * x + y * z)
    cosr_cosp = 1.0 - 2.0 * (x * x + y * y)
    roll = math.atan2(sinr_cosp, cosr_cosp)

    sinp = 2.0 * (w * y - z * x)

    if abs(sinp) >= 1.0:
        pitch = math.copysign(math.pi / 2.0, sinp)
    else:
        pitch = math.asin(sinp)

    return roll, pitch


class StandingPositionBalanceNode(Node):

    def __init__(self):
        super().__init__('standing_position_balance_node')

        self.declare_parameter('update_rate_hz', 100.0)

        self.declare_parameter(
            'joint_state_topic',
            '/joint_states'
        )

        self.declare_parameter(
            'imu_topic',
            '/pelvis_imu_broadcaster/imu'
        )

        self.declare_parameter(
            'candidate_topic',
            '/humanoid/control/standing_position_reference_candidate'
        )

        self.declare_parameter(
            'status_topic',
            '/humanoid/control/standing_position_balance_status'
        )

        self.declare_parameter(
            'control_mode',
            'HOLD'
        )

        self.declare_parameter(
            'enable_balance',
            False
        )

        self.declare_parameter(
            'joint_state_timeout_sec',
            0.10
        )

        self.declare_parameter(
            'imu_timeout_sec',
            0.10
        )

        self.declare_parameter(
            'candidate_time_from_start_sec',
            0.05
        )

        self.declare_parameter(
            'max_abs_correction_rad',
            0.0
        )

        self.command_joints = COMMAND_JOINTS

        self.latest_joint_state: Optional[JointState] = None
        self.latest_imu: Optional[Imu] = None

        self.last_joint_state_time = None
        self.last_imu_time = None

        self.initialized = False

        self.q_actual: Dict[str, float] = {}
        self.q_reference: Dict[str, float] = {}

        self.joint_state_error = 'NOT_RECEIVED'
        self.joint_state_missing_joints: List[str] = []
        self.joint_state_duplicate_joints: List[str] = []
        self.joint_state_nonfinite_joints: List[str] = []
        self.joint_state_message_joint_count = 0

        self.roll = 0.0
        self.pitch = 0.0
        self.roll_rate = 0.0
        self.pitch_rate = 0.0

        self.imu_error = 'NOT_RECEIVED'
        self.imu_quaternion_norm = 0.0
        self.imu_orientation_valid = False
        self.imu_angular_velocity_valid = False

        joint_topic = self.get_parameter(
            'joint_state_topic'
        ).value

        imu_topic = self.get_parameter(
            'imu_topic'
        ).value

        candidate_topic = self.get_parameter(
            'candidate_topic'
        ).value

        status_topic = self.get_parameter(
            'status_topic'
        ).value

        self.create_subscription(
            JointState,
            joint_topic,
            self.joint_state_callback,
            20,
        )

        self.create_subscription(
            Imu,
            imu_topic,
            self.imu_callback,
            20,
        )

        self.candidate_pub = self.create_publisher(
            JointTrajectory,
            candidate_topic,
            10,
        )

        self.status_pub = self.create_publisher(
            String,
            status_topic,
            10,
        )

        update_rate = float(
            self.get_parameter(
                'update_rate_hz'
            ).value
        )

        if update_rate <= 0.0:
            update_rate = 100.0

        self.create_timer(
            1.0 / update_rate,
            self.update,
        )

        self.get_logger().info(
            'standing_position_balance_node started in HOLD mode'
        )

        self.get_logger().info(
            'Balance corrections are DISABLED'
        )

    def joint_state_callback(self, msg: JointState):

        now = self.get_clock().now()

        self.latest_joint_state = msg
        self.last_joint_state_time = now

        self.joint_state_message_joint_count = len(msg.name)

        self.joint_state_missing_joints = []
        self.joint_state_duplicate_joints = []
        self.joint_state_nonfinite_joints = []

        #
        # Basic array validation.
        #
        if len(msg.name) == 0:
            self.joint_state_error = 'EMPTY_MESSAGE'
            return

        if len(msg.name) != len(msg.position):
            self.joint_state_error = 'NAME_POSITION_SIZE_MISMATCH'
            return

        #
        # Reject duplicate joint names.
        #
        seen = set()
        duplicates = []

        for name in msg.name:
            if name in seen:
                duplicates.append(name)
            else:
                seen.add(name)

        if duplicates:
            self.joint_state_duplicate_joints = sorted(
                set(duplicates)
            )
            self.joint_state_error = 'DUPLICATE_JOINT_NAMES'
            return

        #
        # Build name-based state map.
        #
        state = {
            name: float(position)
            for name, position in zip(
                msg.name,
                msg.position
            )
        }

        #
        # Verify all 23 command joints are present.
        #
        missing = [
            joint
            for joint in self.command_joints
            if joint not in state
        ]

        if missing:
            self.joint_state_missing_joints = missing
            self.joint_state_error = 'MISSING_COMMAND_JOINTS'
            return

        #
        # Reject NaN and +/-Inf.
        #
        nonfinite = [
            joint
            for joint in self.command_joints
            if not math.isfinite(state[joint])
        ]

        if nonfinite:
            self.joint_state_nonfinite_joints = nonfinite
            self.joint_state_error = 'NONFINITE_POSITION'
            return

        #
        # Extract exactly the 23 command joints in the
        # contract-defined JTC order.
        #
        self.q_actual = {
            joint: state[joint]
            for joint in self.command_joints
        }

        self.joint_state_error = 'OK'

        #
        # Bumpless first initialization.
        #
        if not self.initialized:

            self.q_reference = dict(
                self.q_actual
            )

            self.initialized = True

            self.get_logger().info(
                'Bumpless initialization complete: '
                'q_reference := q_actual'
            )


    def imu_callback(self, msg: Imu):

        now = self.get_clock().now()

        self.latest_imu = msg
        self.last_imu_time = now

        self.imu_error = 'VALIDATING'
        self.imu_orientation_valid = False
        self.imu_angular_velocity_valid = False

        q = msg.orientation

        quaternion_values = [
            float(q.x),
            float(q.y),
            float(q.z),
            float(q.w),
        ]

        #
        # Reject NaN / Inf quaternion components.
        #
        if not all(
            math.isfinite(value)
            for value in quaternion_values
        ):
            self.imu_error = 'NONFINITE_QUATERNION'
            return

        norm_sq = sum(
            value * value
            for value in quaternion_values
        )

        self.imu_quaternion_norm = math.sqrt(norm_sq)

        #
        # A zero quaternion is invalid.
        #
        if self.imu_quaternion_norm < 1.0e-9:
            self.imu_error = 'ZERO_QUATERNION'
            return

        #
        # Normalize quaternion before Euler conversion.
        #
        qx = quaternion_values[0] / self.imu_quaternion_norm
        qy = quaternion_values[1] / self.imu_quaternion_norm
        qz = quaternion_values[2] / self.imu_quaternion_norm
        qw = quaternion_values[3] / self.imu_quaternion_norm

        self.roll, self.pitch = (
            quaternion_to_roll_pitch(
                qx,
                qy,
                qz,
                qw,
            )
        )

        if not (
            math.isfinite(self.roll)
            and math.isfinite(self.pitch)
        ):
            self.imu_error = 'NONFINITE_ORIENTATION'
            return

        self.imu_orientation_valid = True

        wx = float(msg.angular_velocity.x)
        wy = float(msg.angular_velocity.y)

        if not (
            math.isfinite(wx)
            and math.isfinite(wy)
        ):
            self.imu_error = 'NONFINITE_ANGULAR_VELOCITY'
            return

        self.roll_rate = wx
        self.pitch_rate = wy

        self.imu_angular_velocity_valid = True

        self.imu_error = 'OK'


    def input_age(
        self,
        timestamp
    ) -> Optional[float]:

        if timestamp is None:
            return None

        dt_ns = (
            self.get_clock().now()
            - timestamp
        ).nanoseconds

        return float(dt_ns) * 1e-9

    def publish_candidate(self):

        if not self.initialized:
            return

        msg = JointTrajectory()

        msg.joint_names = list(
            self.command_joints
        )

        point = JointTrajectoryPoint()

        point.positions = [
            self.q_reference[joint]
            for joint in self.command_joints
        ]

        point.velocities = [
            0.0
            for _ in self.command_joints
        ]

        point.accelerations = [
            0.0
            for _ in self.command_joints
        ]

        duration = float(
            self.get_parameter(
                'candidate_time_from_start_sec'
            ).value
        )

        sec = int(duration)
        nanosec = int(
            (duration - sec) * 1e9
        )

        point.time_from_start.sec = sec
        point.time_from_start.nanosec = nanosec

        msg.points.append(point)

        self.candidate_pub.publish(msg)

    def publish_status(
        self,
        joint_valid: bool,
        imu_valid: bool,
    ):

        status = {
            'schema': 1,

            'mode': 'HOLD',

            'balance_enabled': False,

            'initialized':
                bool(self.initialized),

            'joint_state_valid':
                bool(joint_valid),

            'joint_state_error':
                self.joint_state_error,

            'joint_state_message_joint_count':
                self.joint_state_message_joint_count,

            'command_joint_count':
                len(self.command_joints),

            'joint_state_missing_joints':
                self.joint_state_missing_joints,

            'joint_state_duplicate_joints':
                self.joint_state_duplicate_joints,

            'joint_state_nonfinite_joints':
                self.joint_state_nonfinite_joints,

            'imu_valid':
                bool(imu_valid),

            'imu_error':
                self.imu_error,

            'imu_orientation_valid':
                self.imu_orientation_valid,

            'imu_angular_velocity_valid':
                self.imu_angular_velocity_valid,

            'imu_quaternion_norm':
                self.imu_quaternion_norm,

            'roll_rad':
                self.roll,

            'pitch_rad':
                self.pitch,

            'roll_deg':
                math.degrees(self.roll),

            'pitch_deg':
                math.degrees(self.pitch),

            'roll_rate_rad_s':
                self.roll_rate,

            'pitch_rate_rad_s':
                self.pitch_rate,

            'command_joint_count':
                len(self.command_joints),

            'roll_rad':
                self.roll,

            'pitch_rad':
                self.pitch,

            'roll_rate_rad_s':
                self.roll_rate,

            'pitch_rate_rad_s':
                self.pitch_rate,

            'max_abs_correction_rad':
                0.0,

            'candidate_is_command':
                False,

            'direct_jtc_output':
                False,
        }

        msg = String()
        msg.data = json.dumps(
            status,
            separators=(',', ':'),
        )

        self.status_pub.publish(msg)

    def update(self):

        joint_age = self.input_age(
            self.last_joint_state_time
        )

        imu_age = self.input_age(
            self.last_imu_time
        )

        joint_timeout = float(
            self.get_parameter(
                'joint_state_timeout_sec'
            ).value
        )

        imu_timeout = float(
            self.get_parameter(
                'imu_timeout_sec'
            ).value
        )

        joint_valid = (
            joint_age is not None
            and joint_age <= joint_timeout
            and self.joint_state_error == 'OK'
            and len(self.q_actual)
            == len(self.command_joints)
        )

        imu_valid = (
            imu_age is not None
            and imu_age <= imu_timeout
            and self.imu_error == 'OK'
            and self.imu_orientation_valid
            and self.imu_angular_velocity_valid
        )

        if (
            self.initialized
            and joint_valid
            and imu_valid
        ):
            #
            # 05-06.03:
            # HOLD ONLY.
            #
            # No balance law is applied.
            #
            # q_ref remains equal to the
            # initial measured standing pose.
            #
            self.publish_candidate()

        self.publish_status(
            joint_valid,
            imu_valid,
        )


def main(args=None):

    rclpy.init(args=args)

    node = StandingPositionBalanceNode()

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
