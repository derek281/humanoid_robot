#!/usr/bin/env python3

import json
import math
from typing import Dict, List, Optional

import rclpy
from rclpy.node import Node

from sensor_msgs.msg import JointState, Imu
from std_msgs.msg import String
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint
from humanoid_control_msgs.msg import ContactState


BALANCE_STATE_INIT = 'INIT'
BALANCE_STATE_HOLD = 'HOLD'
BALANCE_STATE_ACTIVE = 'ACTIVE'
BALANCE_STATE_FAULT = 'FAULT'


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
            'contact_topic',
            '/humanoid/state/contact'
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
            'initial_state',
            'INIT'
        )

        self.declare_parameter(
            'allow_active_state',
            True
        )

        self.declare_parameter(
            'automatic_fault_recovery',
            True
        )

        self.declare_parameter(
            'fault_recovery_require_valid_inputs',
            True
        )

        self.declare_parameter(
            'active_require_double_support',
            True
        )


        self.declare_parameter(
            'roll_error_deadband_rad',
            0.001
        )

        self.declare_parameter(
            'roll_error_limit_rad',
            0.25
        )


        self.declare_parameter(
            'pitch_error_deadband_rad',
            0.001
        )

        self.declare_parameter(
            'pitch_error_limit_rad',
            0.25
        )


        self.declare_parameter(
            'roll_kp',
            0.20
        )

        self.declare_parameter(
            'roll_kd',
            0.02
        )

        self.declare_parameter(
            'roll_control_output_limit_rad',
            0.05
        )


        self.declare_parameter(
            'pitch_kp',
            0.20
        )

        self.declare_parameter(
            'pitch_kd',
            0.02
        )

        self.declare_parameter(
            'pitch_control_output_limit_rad',
            0.05
        )


        self.declare_parameter(
            'combined_control_limit_rad',
            0.06
        )


        self.declare_parameter(
            'ankle_roll_strategy_enabled',
            True
        )

        self.declare_parameter(
            'ankle_roll_gain',
            0.50
        )

        self.declare_parameter(
            'ankle_roll_correction_limit_rad',
            0.03
        )


        self.declare_parameter(
            'ankle_pitch_strategy_enabled',
            True
        )

        self.declare_parameter(
            'ankle_pitch_gain',
            0.50
        )

        self.declare_parameter(
            'ankle_pitch_correction_limit_rad',
            0.03
        )


        self.declare_parameter(
            'hip_roll_strategy_enabled',
            True
        )

        self.declare_parameter(
            'hip_roll_gain',
            0.25
        )

        self.declare_parameter(
            'hip_roll_correction_limit_rad',
            0.02
        )


        self.declare_parameter(
            'hip_pitch_strategy_enabled',
            True
        )

        self.declare_parameter(
            'hip_pitch_gain',
            0.25
        )

        self.declare_parameter(
            'hip_pitch_correction_limit_rad',
            0.02
        )


        self.declare_parameter(
            'knee_compensation_enabled',
            True
        )

        self.declare_parameter(
            'knee_pitch_gain',
            -0.125
        )

        self.declare_parameter(
            'knee_correction_limit_rad',
            0.015
        )


        self.declare_parameter(
            'final_balance_correction_limit_rad',
            0.03
        )

        self.declare_parameter(
            'require_finite_candidate_positions',
            True
        )


        self.declare_parameter(
            'reference_velocity_limit_rad_s',
            0.50
        )

        self.declare_parameter(
            'reference_acceleration_limit_rad_s2',
            2.00
        )

        self.declare_parameter(
            'reference_limiter_dt_max_sec',
            0.10
        )


        self.declare_parameter(
            'command_source_arbitration_enabled',
            True
        )

        self.declare_parameter(
            'command_source_name',
            'STANDING_BALANCE'
        )

        self.declare_parameter(
            'command_source_priority',
            50
        )

        self.declare_parameter(
            'command_source_selected',
            False
        )


        self.declare_parameter(
            'joint_limit_interlock_enabled',
            True
        )

        self.declare_parameter(
            'joint_limit_status_topic',
            '/humanoid/safety/joint_limit_status'
        )

        self.declare_parameter(
            'joint_limit_status_timeout_sec',
            0.50
        )


        self.declare_parameter(
            'static_qualification_duration_sec',
            30.0
        )

        self.declare_parameter(
            'static_roll_error_limit_rad',
            0.01
        )

        self.declare_parameter(
            'static_pitch_error_limit_rad',
            0.01
        )

        self.declare_parameter(
            'static_combined_correction_limit_rad',
            0.02
        )

        self.declare_parameter(
            'static_joint_correction_limit_rad',
            0.02
        )

        self.declare_parameter(
            'static_reference_velocity_limit_rad_s',
            0.10
        )

        self.declare_parameter(
            'static_reference_acceleration_limit_rad_s2',
            1.00
        )


        self.declare_parameter(
            'positive_roll_test_target_rad',
            0.03
        )


        self.declare_parameter(
            'positive_roll_test_detection_error_rad',
            0.01
        )

        self.declare_parameter(
            'positive_roll_test_recovery_error_rad',
            0.01
        )

        self.declare_parameter(
            'positive_roll_test_timeout_sec',
            5.0
        )


        self.declare_parameter(
            'start_positive_roll_test',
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
            'contact_timeout_sec',
            0.25
        )

        self.declare_parameter(
            'minimum_contact_confidence',
            0.50
        )

        self.declare_parameter(
            'initialization_require_double_support',
            True
        )

        self.declare_parameter(
            'initialization_require_stationary',
            True
        )

        self.declare_parameter(
            'initialization_minimum_contact_confidence',
            0.50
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
        self.latest_contact: Optional[ContactState] = None

        self.last_joint_state_time = None
        self.last_imu_time = None
        self.last_contact_time = None

        self.initialized = False

        self.q_actual: Dict[str, float] = {}
        self.q_nominal: Dict[str, float] = {}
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

        self.roll_reference = 0.0
        self.pitch_reference = 0.0

        self.roll_error_raw_rad = 0.0
        self.roll_error_filtered_rad = 0.0

        self.roll_error_deadband_active = False
        self.roll_error_saturated = False


        self.pitch_error_raw_rad = 0.0
        self.pitch_error_filtered_rad = 0.0

        self.pitch_error_deadband_active = False
        self.pitch_error_saturated = False


        self.roll_control_p_term_rad = 0.0
        self.roll_control_d_term_rad = 0.0

        self.roll_control_output_unclamped_rad = 0.0
        self.roll_control_output_rad = 0.0

        self.roll_control_output_saturated = False


        self.pitch_control_p_term_rad = 0.0
        self.pitch_control_d_term_rad = 0.0

        self.pitch_control_output_unclamped_rad = 0.0
        self.pitch_control_output_rad = 0.0

        self.pitch_control_output_saturated = False


        self.combined_roll_output_rad = 0.0
        self.combined_pitch_output_rad = 0.0

        self.combined_control_norm_unclamped_rad = 0.0
        self.combined_control_norm_rad = 0.0

        self.combined_control_scale = 1.0
        self.combined_control_saturated = False


        self.left_ankle_roll_correction_rad = 0.0
        self.right_ankle_roll_correction_rad = 0.0

        self.ankle_roll_strategy_saturated = False
        self.ankle_roll_strategy_active = False


        self.left_ankle_pitch_correction_rad = 0.0
        self.right_ankle_pitch_correction_rad = 0.0

        self.ankle_pitch_strategy_saturated = False
        self.ankle_pitch_strategy_active = False


        self.left_hip_roll_correction_rad = 0.0
        self.right_hip_roll_correction_rad = 0.0

        self.hip_roll_strategy_saturated = False
        self.hip_roll_strategy_active = False


        self.left_hip_pitch_correction_rad = 0.0
        self.right_hip_pitch_correction_rad = 0.0

        self.hip_pitch_strategy_saturated = False
        self.hip_pitch_strategy_active = False


        self.left_knee_correction_rad = 0.0
        self.right_knee_correction_rad = 0.0

        self.knee_compensation_saturated = False
        self.knee_compensation_active = False


        self.balance_joint_corrections = {}
        self.balance_corrected_joint_count = 0
        self.balance_allocation_valid = False


        self.final_limited_joint_corrections = {}

        self.final_correction_saturated = False
        self.final_correction_saturated_joints = []

        self.candidate_position_envelope_valid = False
        self.candidate_position_nonfinite_joints = []

        self.final_max_abs_correction_rad = 0.0


        self.limited_reference_positions = {}
        self.limited_reference_velocities = {}
        self.limited_reference_accelerations = {}

        self.reference_limiter_initialized = False
        self.reference_limiter_last_time_sec = None

        self.reference_velocity_saturated = False
        self.reference_acceleration_saturated = False

        self.reference_velocity_saturated_joints = []
        self.reference_acceleration_saturated_joints = []

        self.reference_max_abs_velocity_rad_s = 0.0
        self.reference_max_abs_acceleration_rad_s2 = 0.0

        self.reference_limiter_valid = False


        self.generated_reference_positions = []
        self.generated_reference_velocities = []
        self.generated_reference_accelerations = []

        self.reference_generator_valid = False
        self.reference_generator_error = 'NOT_GENERATED'
        self.reference_generator_joint_count = 0


        self.candidate_message_valid = False
        self.candidate_message_error = 'NOT_BUILT'

        self.candidate_message_joint_count = 0
        self.candidate_message_point_count = 0

        self.candidate_message_position_count = 0
        self.candidate_message_velocity_count = 0
        self.candidate_message_acceleration_count = 0
        self.candidate_message_effort_count = 0

        self.candidate_message_time_from_start_sec = 0.0


        self.balance_diagnostic_level = 'UNKNOWN'
        self.balance_diagnostic_reason = 'NOT_EVALUATED'
        self.balance_diagnostic_ok = False

        self.balance_diagnostic_warning_count = 0
        self.balance_diagnostic_error_count = 0

        self.balance_diagnostic_warnings = []
        self.balance_diagnostic_errors = []


        self.command_source_selected = False
        self.command_source_available = False
        self.command_source_eligible = False
        self.command_source_reason = 'NOT_EVALUATED'


        self.previous_command_source_selected = False

        self.source_transfer_pending = False
        self.source_transfer_initialized = False
        self.source_transfer_count = 0
        self.source_transfer_reason = 'NOT_REQUESTED'

        self.source_transfer_max_position_jump_rad = 0.0


        self.joint_limit_status_received = False
        self.joint_limit_status_valid = False
        self.joint_limit_status_name = 'UNKNOWN'
        self.joint_limit_status_reason = 'NOT_RECEIVED'

        self.joint_limit_status_last_time_sec = None
        self.joint_limit_status_age_sec = float('inf')

        self.joint_limit_interlock_authorized = False
        self.joint_limit_interlock_reason = 'NOT_EVALUATED'


        self.static_qualification_active = False
        self.static_qualification_complete = False
        self.static_qualification_pass = False

        self.static_qualification_start_time_sec = None
        self.static_qualification_elapsed_sec = 0.0

        self.static_qualification_reason = 'NOT_STARTED'

        self.static_qualification_ready_previous = False

        self.static_qualification_max_abs_roll_error_rad = 0.0
        self.static_qualification_max_abs_pitch_error_rad = 0.0
        self.static_qualification_max_combined_correction_rad = 0.0
        self.static_qualification_max_joint_correction_rad = 0.0
        self.static_qualification_max_reference_velocity_rad_s = 0.0
        self.static_qualification_max_reference_acceleration_rad_s2 = 0.0


        self.positive_roll_test_active = False
        self.positive_roll_test_complete = False
        self.positive_roll_test_pass = False
        self.positive_roll_test_reason = 'NOT_STARTED'

        self.positive_roll_test_start_time_sec = None
        self.positive_roll_test_elapsed_sec = 0.0

        self.positive_roll_test_peak_error_rad = 0.0
        self.positive_roll_test_peak_control_rad = 0.0

        self.positive_roll_test_disturbance_detected = False
        self.positive_roll_test_initial_error_sign_ok = False
        self.positive_roll_test_control_sign_ok = False
        self.positive_roll_test_recovered = False
        self.previous_start_positive_roll_test = False

        self.orientation_reference_initialized = False
        self.nominal_reference_initialized = False

        self.initialization_reason = 'WAITING_FOR_VALID_INPUTS'


        self.balance_state = BALANCE_STATE_INIT
        self.previous_balance_state = BALANCE_STATE_INIT

        self.balance_state_reason = 'NODE_START'

        self.balance_requested = False

        self.balance_state_transition_count = 0

        self.fault_latched = False

        self.imu_error = 'NOT_RECEIVED'
        self.imu_quaternion_norm = 0.0
        self.imu_orientation_valid = False
        self.imu_angular_velocity_valid = False

        self.contact_error = 'NOT_RECEIVED'
        self.contact_valid = False

        self.support_mode = 0

        self.left_contact = False
        self.right_contact = False

        self.left_contact_confidence = 0.0
        self.right_contact_confidence = 0.0

        self.contact_estimate_valid = False
        self.contact_synchronized_inputs = False
        self.pelvis_stationary = False

        self.contact_status_message = ''

        joint_topic = self.get_parameter(
            'joint_state_topic'
        ).value

        imu_topic = self.get_parameter(
            'imu_topic'
        ).value

        contact_topic = self.get_parameter(
            'contact_topic'
        ).value

        candidate_topic = self.get_parameter(
            'candidate_topic'
        ).value

        status_topic = self.get_parameter(
            'status_topic'
        ).value

        self.joint_limit_status_sub = self.create_subscription(
            String,
            str(
                self.get_parameter(
                    'joint_limit_status_topic'
                ).value
            ),
            self.joint_limit_status_callback,
            10,
        )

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

        self.create_subscription(
            ContactState,
            contact_topic,
            self.contact_callback,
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
        # Do not initialize the complete standing reference
        # here.
        #
        # 05-06.07 requires joint state + IMU + valid
        # double-support contact before freezing the
        # nominal standing reference.
        #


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


    def contact_callback(self, msg: ContactState):

        now = self.get_clock().now()

        self.latest_contact = msg
        self.last_contact_time = now

        self.contact_error = 'VALIDATING'
        self.contact_valid = False

        self.support_mode = int(
            msg.support_mode
        )

        self.left_contact = bool(
            msg.left_contact
        )

        self.right_contact = bool(
            msg.right_contact
        )

        self.left_contact_confidence = float(
            msg.left_contact_confidence
        )

        self.right_contact_confidence = float(
            msg.right_contact_confidence
        )

        self.contact_estimate_valid = bool(
            msg.estimate_valid
        )

        self.contact_synchronized_inputs = bool(
            msg.synchronized_inputs
        )

        self.pelvis_stationary = bool(
            msg.pelvis_stationary
        )

        self.contact_status_message = str(
            msg.status_message
        )

        #
        # Reject non-finite confidence values.
        #
        if not (
            math.isfinite(
                self.left_contact_confidence
            )
            and math.isfinite(
                self.right_contact_confidence
            )
        ):
            self.contact_error = (
                'NONFINITE_CONTACT_CONFIDENCE'
            )
            return

        #
        # Contact estimator itself must declare
        # the estimate valid.
        #
        if not self.contact_estimate_valid:
            self.contact_error = (
                'ESTIMATE_INVALID'
            )
            return

        #
        # Inputs used by the contact estimator must
        # be synchronized.
        #
        if not self.contact_synchronized_inputs:
            self.contact_error = (
                'INPUTS_NOT_SYNCHRONIZED'
            )
            return

        minimum_confidence = float(
            self.get_parameter(
                'minimum_contact_confidence'
            ).value
        )

        #
        # For a foot declared in contact, require
        # adequate confidence.
        #
        if (
            self.left_contact
            and self.left_contact_confidence
            < minimum_confidence
        ):
            self.contact_error = (
                'LEFT_CONTACT_LOW_CONFIDENCE'
            )
            return

        if (
            self.right_contact
            and self.right_contact_confidence
            < minimum_confidence
        ):
            self.contact_error = (
                'RIGHT_CONTACT_LOW_CONFIDENCE'
            )
            return

        self.contact_valid = True
        self.contact_error = 'OK'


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

    def update_roll_error_estimate(self):

        #
        # Roll error is meaningful only after
        # bumpless orientation reference capture.
        #
        if not self.orientation_reference_initialized:

            self.roll_error_raw_rad = 0.0
            self.roll_error_filtered_rad = 0.0

            self.roll_error_deadband_active = False
            self.roll_error_saturated = False

            return

        raw_error = (
            float(self.roll_reference)
            - float(self.roll)
        )

        if not math.isfinite(raw_error):

            self.roll_error_raw_rad = 0.0
            self.roll_error_filtered_rad = 0.0

            self.roll_error_deadband_active = False
            self.roll_error_saturated = False

            return

        self.roll_error_raw_rad = raw_error

        deadband = abs(
            float(
                self.get_parameter(
                    'roll_error_deadband_rad'
                ).value
            )
        )

        limit = abs(
            float(
                self.get_parameter(
                    'roll_error_limit_rad'
                ).value
            )
        )

        #
        # Deadband:
        #
        # Preserve zero around the nominal standing pose
        # so IMU numerical noise does not later create
        # unnecessary ankle/hip activity.
        #
        if abs(raw_error) <= deadband:

            filtered_error = 0.0
            self.roll_error_deadband_active = True

        else:

            #
            # Remove the deadband offset continuously:
            #
            # e_db = sign(e) * (|e| - deadband)
            #
            filtered_error = math.copysign(
                abs(raw_error) - deadband,
                raw_error,
            )

            self.roll_error_deadband_active = False

        #
        # Diagnostic/error limiting.
        #
        # This is NOT yet a joint correction limit.
        #
        if limit > 0.0:

            limited_error = max(
                -limit,
                min(
                    limit,
                    filtered_error,
                ),
            )

        else:
            limited_error = filtered_error

        self.roll_error_saturated = (
            abs(limited_error - filtered_error)
            > 1.0e-12
        )

        self.roll_error_filtered_rad = (
            limited_error
        )


    def update_pitch_error_estimate(self):

        #
        # Pitch error is meaningful only after
        # orientation reference initialization.
        #
        if not self.orientation_reference_initialized:

            self.pitch_error_raw_rad = 0.0
            self.pitch_error_filtered_rad = 0.0

            self.pitch_error_deadband_active = False
            self.pitch_error_saturated = False

            return

        raw_error = (
            float(self.pitch_reference)
            - float(self.pitch)
        )

        if not math.isfinite(raw_error):

            self.pitch_error_raw_rad = 0.0
            self.pitch_error_filtered_rad = 0.0

            self.pitch_error_deadband_active = False
            self.pitch_error_saturated = False

            return

        self.pitch_error_raw_rad = raw_error

        deadband = abs(
            float(
                self.get_parameter(
                    'pitch_error_deadband_rad'
                ).value
            )
        )

        limit = abs(
            float(
                self.get_parameter(
                    'pitch_error_limit_rad'
                ).value
            )
        )

        #
        # Deadband.
        #
        if abs(raw_error) <= deadband:

            filtered_error = 0.0
            self.pitch_error_deadband_active = True

        else:

            filtered_error = math.copysign(
                abs(raw_error) - deadband,
                raw_error,
            )

            self.pitch_error_deadband_active = False

        #
        # Diagnostic pitch-error limit.
        #
        if limit > 0.0:

            limited_error = max(
                -limit,
                min(
                    limit,
                    filtered_error,
                ),
            )

        else:
            limited_error = filtered_error

        self.pitch_error_saturated = (
            abs(limited_error - filtered_error)
            > 1.0e-12
        )

        self.pitch_error_filtered_rad = (
            limited_error
        )


    def update_roll_pd_controller(self):

        #
        # Section 05-06.11:
        #
        # Compute roll PD output only.
        #
        # DO NOT apply this output to joints yet.
        #
        self.roll_control_p_term_rad = 0.0
        self.roll_control_d_term_rad = 0.0

        self.roll_control_output_unclamped_rad = 0.0
        self.roll_control_output_rad = 0.0

        self.roll_control_output_saturated = False

        #
        # Controller output is computed only while ACTIVE.
        #
        if self.balance_state != BALANCE_STATE_ACTIVE:
            return

        if not self.orientation_reference_initialized:
            return

        if not self.imu_orientation_valid:
            return

        if not self.imu_angular_velocity_valid:
            return

        kp = float(
            self.get_parameter(
                'roll_kp'
            ).value
        )

        kd = float(
            self.get_parameter(
                'roll_kd'
            ).value
        )

        output_limit = abs(
            float(
                self.get_parameter(
                    'roll_control_output_limit_rad'
                ).value
            )
        )

        #
        # P term:
        #
        # e_phi = phi_ref - phi
        #
        p_term = (
            kp
            * self.roll_error_filtered_rad
        )

        #
        # D term:
        #
        # desired roll rate = 0
        #
        # rate error = -roll_rate
        #
        d_term = (
            -kd
            * self.roll_rate
        )

        if not (
            math.isfinite(p_term)
            and math.isfinite(d_term)
        ):
            return

        raw_output = (
            p_term
            + d_term
        )

        if not math.isfinite(raw_output):
            return

        if output_limit > 0.0:

            output = max(
                -output_limit,
                min(
                    output_limit,
                    raw_output,
                ),
            )

        else:

            output = raw_output

        self.roll_control_p_term_rad = p_term
        self.roll_control_d_term_rad = d_term

        self.roll_control_output_unclamped_rad = (
            raw_output
        )

        self.roll_control_output_rad = output

        self.roll_control_output_saturated = (
            abs(output - raw_output)
            > 1.0e-12
        )


    def update_pitch_pd_controller(self):

        #
        # Section 05-06.12:
        #
        # Compute pitch PD output only.
        #
        # DO NOT apply this output to joints yet.
        #
        self.pitch_control_p_term_rad = 0.0
        self.pitch_control_d_term_rad = 0.0

        self.pitch_control_output_unclamped_rad = 0.0
        self.pitch_control_output_rad = 0.0

        self.pitch_control_output_saturated = False

        #
        # Only calculate while ACTIVE.
        #
        if self.balance_state != BALANCE_STATE_ACTIVE:
            return

        if not self.orientation_reference_initialized:
            return

        if not self.imu_orientation_valid:
            return

        if not self.imu_angular_velocity_valid:
            return

        kp = float(
            self.get_parameter(
                'pitch_kp'
            ).value
        )

        kd = float(
            self.get_parameter(
                'pitch_kd'
            ).value
        )

        output_limit = abs(
            float(
                self.get_parameter(
                    'pitch_control_output_limit_rad'
                ).value
            )
        )

        #
        # P:
        #
        # e_theta = theta_ref - theta
        #
        p_term = (
            kp
            * self.pitch_error_filtered_rad
        )

        #
        # D:
        #
        # desired pitch rate = 0
        #
        # rate error = -pitch_rate
        #
        d_term = (
            -kd
            * self.pitch_rate
        )

        if not (
            math.isfinite(p_term)
            and math.isfinite(d_term)
        ):
            return

        raw_output = (
            p_term
            + d_term
        )

        if not math.isfinite(raw_output):
            return

        if output_limit > 0.0:

            output = max(
                -output_limit,
                min(
                    output_limit,
                    raw_output,
                ),
            )

        else:

            output = raw_output

        self.pitch_control_p_term_rad = p_term
        self.pitch_control_d_term_rad = d_term

        self.pitch_control_output_unclamped_rad = (
            raw_output
        )

        self.pitch_control_output_rad = (
            output
        )

        self.pitch_control_output_saturated = (
            abs(output - raw_output)
            > 1.0e-12
        )


    def update_combined_balance_controller(self):

        #
        # Section 05-06.13:
        #
        # Combine validated roll and pitch PD outputs.
        #
        # Still diagnostic-only.
        #
        self.combined_roll_output_rad = 0.0
        self.combined_pitch_output_rad = 0.0

        self.combined_control_norm_unclamped_rad = 0.0
        self.combined_control_norm_rad = 0.0

        self.combined_control_scale = 1.0
        self.combined_control_saturated = False

        if self.balance_state != BALANCE_STATE_ACTIVE:
            return

        roll_output = float(
            self.roll_control_output_rad
        )

        pitch_output = float(
            self.pitch_control_output_rad
        )

        if not (
            math.isfinite(roll_output)
            and math.isfinite(pitch_output)
        ):
            return

        raw_norm = math.hypot(
            roll_output,
            pitch_output,
        )

        if not math.isfinite(raw_norm):
            return

        limit = abs(
            float(
                self.get_parameter(
                    'combined_control_limit_rad'
                ).value
            )
        )

        scale = 1.0

        if (
            limit > 0.0
            and raw_norm > limit
            and raw_norm > 1.0e-12
        ):
            scale = (
                limit
                / raw_norm
            )

        combined_roll = (
            roll_output
            * scale
        )

        combined_pitch = (
            pitch_output
            * scale
        )

        combined_norm = math.hypot(
            combined_roll,
            combined_pitch,
        )

        self.combined_roll_output_rad = (
            combined_roll
        )

        self.combined_pitch_output_rad = (
            combined_pitch
        )

        self.combined_control_norm_unclamped_rad = (
            raw_norm
        )

        self.combined_control_norm_rad = (
            combined_norm
        )

        self.combined_control_scale = (
            scale
        )

        self.combined_control_saturated = (
            scale < (1.0 - 1.0e-12)
        )


    def update_ankle_roll_strategy(self):

        #
        # Reset each cycle.
        #
        self.left_ankle_roll_correction_rad = 0.0
        self.right_ankle_roll_correction_rad = 0.0

        self.ankle_roll_strategy_saturated = False
        self.ankle_roll_strategy_active = False

        #
        # Keep q_reference equal to nominal outside ACTIVE.
        #
        if self.q_nominal:
            self.q_reference = dict(
                self.q_nominal
            )

        if self.balance_state != BALANCE_STATE_ACTIVE:
            return

        enabled = bool(
            self.get_parameter(
                'ankle_roll_strategy_enabled'
            ).value
        )

        if not enabled:
            return

        if not self.q_nominal:
            return

        gain = float(
            self.get_parameter(
                'ankle_roll_gain'
            ).value
        )

        limit = abs(
            float(
                self.get_parameter(
                    'ankle_roll_correction_limit_rad'
                ).value
            )
        )

        raw_correction = (
            gain
            * float(
                self.combined_roll_output_rad
            )
        )

        if not math.isfinite(raw_correction):
            return

        if limit > 0.0:

            correction = max(
                -limit,
                min(
                    limit,
                    raw_correction,
                ),
            )

        else:

            correction = raw_correction

        self.ankle_roll_strategy_saturated = (
            abs(
                correction
                - raw_correction
            )
            > 1.0e-12
        )

        #
        # Initial ankle-roll strategy:
        #
        # same-sign correction to both ankle-roll joints.
        #
        self.left_ankle_roll_correction_rad = (
            correction
        )

        self.right_ankle_roll_correction_rad = (
            correction
        )

        self.ankle_roll_strategy_active = True

        #
        # Candidate reference is always constructed from
        # the frozen nominal pose plus the bounded
        # balance correction.
        #
        self.q_reference = dict(
            self.q_nominal
        )

        self.q_reference[
            'left_ankle_roll_joint'
        ] = (
            self.q_nominal[
                'left_ankle_roll_joint'
            ]
            + correction
        )

        self.q_reference[
            'right_ankle_roll_joint'
        ] = (
            self.q_nominal[
                'right_ankle_roll_joint'
            ]
            + correction
        )


    def update_ankle_pitch_strategy(self):

        self.left_ankle_pitch_correction_rad = 0.0
        self.right_ankle_pitch_correction_rad = 0.0

        self.ankle_pitch_strategy_saturated = False
        self.ankle_pitch_strategy_active = False

        if self.balance_state != BALANCE_STATE_ACTIVE:
            return

        enabled = bool(
            self.get_parameter(
                'ankle_pitch_strategy_enabled'
            ).value
        )

        if not enabled:
            return

        if not self.q_nominal:
            return

        gain = float(
            self.get_parameter(
                'ankle_pitch_gain'
            ).value
        )

        limit = abs(
            float(
                self.get_parameter(
                    'ankle_pitch_correction_limit_rad'
                ).value
            )
        )

        raw_correction = (
            gain
            * float(
                self.combined_pitch_output_rad
            )
        )

        if not math.isfinite(raw_correction):
            return

        if limit > 0.0:

            correction = max(
                -limit,
                min(
                    limit,
                    raw_correction,
                ),
            )

        else:

            correction = raw_correction

        self.ankle_pitch_strategy_saturated = (
            abs(
                correction
                - raw_correction
            )
            > 1.0e-12
        )

        self.left_ankle_pitch_correction_rad = (
            correction
        )

        self.right_ankle_pitch_correction_rad = (
            correction
        )

        self.ankle_pitch_strategy_active = True

        #
        # IMPORTANT:
        #
        # Do NOT reset q_reference here.
        #
        # The ankle-roll strategy may already have
        # modified q_reference during this cycle.
        #
        self.q_reference[
            'left_ankle_pitch_joint'
        ] = (
            self.q_nominal[
                'left_ankle_pitch_joint'
            ]
            + correction
        )

        self.q_reference[
            'right_ankle_pitch_joint'
        ] = (
            self.q_nominal[
                'right_ankle_pitch_joint'
            ]
            + correction
        )


    def update_hip_roll_strategy(self):

        self.left_hip_roll_correction_rad = 0.0
        self.right_hip_roll_correction_rad = 0.0

        self.hip_roll_strategy_saturated = False
        self.hip_roll_strategy_active = False

        if self.balance_state != BALANCE_STATE_ACTIVE:
            return

        enabled = bool(
            self.get_parameter(
                'hip_roll_strategy_enabled'
            ).value
        )

        if not enabled:
            return

        if not self.q_nominal:
            return

        gain = float(
            self.get_parameter(
                'hip_roll_gain'
            ).value
        )

        limit = abs(
            float(
                self.get_parameter(
                    'hip_roll_correction_limit_rad'
                ).value
            )
        )

        raw_correction = (
            gain
            * float(
                self.combined_roll_output_rad
            )
        )

        if not math.isfinite(raw_correction):
            return

        if limit > 0.0:

            correction = max(
                -limit,
                min(
                    limit,
                    raw_correction,
                ),
            )

        else:

            correction = raw_correction

        self.hip_roll_strategy_saturated = (
            abs(
                correction
                - raw_correction
            )
            > 1.0e-12
        )

        self.left_hip_roll_correction_rad = (
            correction
        )

        self.right_hip_roll_correction_rad = (
            correction
        )

        self.hip_roll_strategy_active = True

        #
        # Do NOT reset q_reference here.
        #
        # q_reference already contains the ankle
        # corrections from this control cycle.
        #
        self.q_reference[
            'left_hip_roll_joint'
        ] = (
            self.q_nominal[
                'left_hip_roll_joint'
            ]
            + correction
        )

        self.q_reference[
            'right_hip_roll_joint'
        ] = (
            self.q_nominal[
                'right_hip_roll_joint'
            ]
            + correction
        )


    def update_hip_pitch_strategy(self):

        self.left_hip_pitch_correction_rad = 0.0
        self.right_hip_pitch_correction_rad = 0.0

        self.hip_pitch_strategy_saturated = False
        self.hip_pitch_strategy_active = False

        if self.balance_state != BALANCE_STATE_ACTIVE:
            return

        enabled = bool(
            self.get_parameter(
                'hip_pitch_strategy_enabled'
            ).value
        )

        if not enabled:
            return

        if not self.q_nominal:
            return

        gain = float(
            self.get_parameter(
                'hip_pitch_gain'
            ).value
        )

        limit = abs(
            float(
                self.get_parameter(
                    'hip_pitch_correction_limit_rad'
                ).value
            )
        )

        raw_correction = (
            gain
            * float(
                self.combined_pitch_output_rad
            )
        )

        if not math.isfinite(raw_correction):
            return

        if limit > 0.0:

            correction = max(
                -limit,
                min(
                    limit,
                    raw_correction,
                ),
            )

        else:

            correction = raw_correction

        self.hip_pitch_strategy_saturated = (
            abs(
                correction
                - raw_correction
            )
            > 1.0e-12
        )

        self.left_hip_pitch_correction_rad = (
            correction
        )

        self.right_hip_pitch_correction_rad = (
            correction
        )

        self.hip_pitch_strategy_active = True

        #
        # Do NOT reset q_reference.
        #
        # Previous strategies have already written their
        # candidate corrections during this control cycle.
        #
        self.q_reference[
            'left_hip_pitch_joint'
        ] = (
            self.q_nominal[
                'left_hip_pitch_joint'
            ]
            + correction
        )

        self.q_reference[
            'right_hip_pitch_joint'
        ] = (
            self.q_nominal[
                'right_hip_pitch_joint'
            ]
            + correction
        )


    def update_knee_compensation_strategy(self):

        self.left_knee_correction_rad = 0.0
        self.right_knee_correction_rad = 0.0

        self.knee_compensation_saturated = False
        self.knee_compensation_active = False

        if self.balance_state != BALANCE_STATE_ACTIVE:
            return

        enabled = bool(
            self.get_parameter(
                'knee_compensation_enabled'
            ).value
        )

        if not enabled:
            return

        if not self.q_nominal:
            return

        gain = float(
            self.get_parameter(
                'knee_pitch_gain'
            ).value
        )

        limit = abs(
            float(
                self.get_parameter(
                    'knee_correction_limit_rad'
                ).value
            )
        )

        raw_correction = (
            gain
            * float(
                self.combined_pitch_output_rad
            )
        )

        if not math.isfinite(raw_correction):
            return

        if limit > 0.0:

            correction = max(
                -limit,
                min(
                    limit,
                    raw_correction,
                ),
            )

        else:

            correction = raw_correction

        self.knee_compensation_saturated = (
            abs(
                correction
                - raw_correction
            )
            > 1.0e-12
        )

        self.left_knee_correction_rad = (
            correction
        )

        self.right_knee_correction_rad = (
            correction
        )

        self.knee_compensation_active = True

        #
        # Do NOT reset q_reference here.
        #
        # Previous strategies have already contributed
        # ankle and hip corrections this cycle.
        #
        self.q_reference[
            'left_knee_joint'
        ] = (
            self.q_nominal[
                'left_knee_joint'
            ]
            + correction
        )

        self.q_reference[
            'right_knee_joint'
        ] = (
            self.q_nominal[
                'right_knee_joint'
            ]
            + correction
        )


    def update_joint_correction_allocation(self):

        #
        # Layer 05-06.19
        #
        # Build one canonical balance correction map.
        #
        self.balance_joint_corrections = {}

        self.balance_corrected_joint_count = 0
        self.balance_allocation_valid = False

        if not self.q_nominal:
            return

        #
        # Explicit correction ownership.
        #
        correction_map = {
            'left_hip_roll_joint':
                self.left_hip_roll_correction_rad,

            'left_hip_pitch_joint':
                self.left_hip_pitch_correction_rad,

            'left_knee_joint':
                self.left_knee_correction_rad,

            'left_ankle_pitch_joint':
                self.left_ankle_pitch_correction_rad,

            'left_ankle_roll_joint':
                self.left_ankle_roll_correction_rad,

            'right_hip_roll_joint':
                self.right_hip_roll_correction_rad,

            'right_hip_pitch_joint':
                self.right_hip_pitch_correction_rad,

            'right_knee_joint':
                self.right_knee_correction_rad,

            'right_ankle_pitch_joint':
                self.right_ankle_pitch_correction_rad,

            'right_ankle_roll_joint':
                self.right_ankle_roll_correction_rad,
        }

        #
        # Validate map entries before constructing q_reference.
        #
        for joint_name, correction in correction_map.items():

            if joint_name not in self.q_nominal:
                return

            if not math.isfinite(
                float(correction)
            ):
                return

        #
        # Always rebuild q_reference from frozen nominal.
        #
        self.q_reference = dict(
            self.q_nominal
        )

        #
        # Apply only explicit allocation entries.
        #
        for joint_name, correction in correction_map.items():

            correction = float(
                correction
            )

            self.balance_joint_corrections[
                joint_name
            ] = correction

            self.q_reference[
                joint_name
            ] = (
                float(
                    self.q_nominal[
                        joint_name
                    ]
                )
                + correction
            )

        self.balance_corrected_joint_count = sum(
            1
            for correction
            in self.balance_joint_corrections.values()
            if abs(
                float(correction)
            ) > 1.0e-12
        )

        self.balance_allocation_valid = True


    def update_final_position_correction_limits(self):

        #
        # Layer 05-06.20
        #
        # Final defensive shaping of the 10-joint balance
        # correction vector.
        #
        self.final_limited_joint_corrections = {}

        self.final_correction_saturated = False
        self.final_correction_saturated_joints = []

        self.candidate_position_envelope_valid = False
        self.candidate_position_nonfinite_joints = []

        self.final_max_abs_correction_rad = 0.0

        if not self.balance_allocation_valid:
            return

        if not self.q_nominal:
            return

        final_limit = abs(
            float(
                self.get_parameter(
                    'final_balance_correction_limit_rad'
                ).value
            )
        )

        #
        # Begin again from the frozen nominal pose.
        #
        final_reference = dict(
            self.q_nominal
        )

        for (
            joint_name,
            raw_correction
        ) in self.balance_joint_corrections.items():

            raw_correction = float(
                raw_correction
            )

            if not math.isfinite(
                raw_correction
            ):
                return

            if final_limit > 0.0:

                limited_correction = max(
                    -final_limit,
                    min(
                        final_limit,
                        raw_correction,
                    ),
                )

            else:

                limited_correction = (
                    raw_correction
                )

            if (
                abs(
                    limited_correction
                    - raw_correction
                )
                > 1.0e-12
            ):
                self.final_correction_saturated = True

                self.final_correction_saturated_joints.append(
                    joint_name
                )

            self.final_limited_joint_corrections[
                joint_name
            ] = limited_correction

            final_reference[
                joint_name
            ] = (
                float(
                    self.q_nominal[
                        joint_name
                    ]
                )
                + limited_correction
            )

        #
        # Validate the entire 23-joint candidate,
        # including joints not controlled by balance.
        #
        require_finite = bool(
            self.get_parameter(
                'require_finite_candidate_positions'
            ).value
        )

        if require_finite:

            for joint_name in self.command_joints:

                if joint_name not in final_reference:

                    self.candidate_position_nonfinite_joints.append(
                        joint_name
                    )

                    continue

                position = float(
                    final_reference[
                        joint_name
                    ]
                )

                if not math.isfinite(
                    position
                ):
                    self.candidate_position_nonfinite_joints.append(
                        joint_name
                    )

        if self.candidate_position_nonfinite_joints:
            return

        self.q_reference = (
            final_reference
        )

        if self.final_limited_joint_corrections:

            self.final_max_abs_correction_rad = max(
                abs(
                    float(correction)
                )
                for correction
                in self.final_limited_joint_corrections.values()
            )

        self.candidate_position_envelope_valid = True


    def update_reference_rate_limiter(self):

        self.reference_velocity_saturated = False
        self.reference_acceleration_saturated = False

        self.reference_velocity_saturated_joints = []
        self.reference_acceleration_saturated_joints = []

        self.reference_max_abs_velocity_rad_s = 0.0
        self.reference_max_abs_acceleration_rad_s2 = 0.0

        self.reference_limiter_valid = False

        if not self.candidate_position_envelope_valid:
            return

        if not self.q_reference:
            return

        now_sec = (
            self.get_clock().now().nanoseconds
            * 1.0e-9
        )

        #
        # Bumpless limiter initialization:
        #
        # Start exactly from the current target reference
        # with zero reference velocity and acceleration.
        #
        if (
            not self.reference_limiter_initialized
            or not self.limited_reference_positions
            or self.reference_limiter_last_time_sec is None
        ):

            self.limited_reference_positions = {
                joint_name:
                    float(
                        self.q_reference[
                            joint_name
                        ]
                    )
                for joint_name
                in self.command_joints
            }

            self.limited_reference_velocities = {
                joint_name: 0.0
                for joint_name
                in self.command_joints
            }

            self.limited_reference_accelerations = {
                joint_name: 0.0
                for joint_name
                in self.command_joints
            }

            self.reference_limiter_initialized = True
            self.reference_limiter_last_time_sec = now_sec

            self.q_reference = dict(
                self.limited_reference_positions
            )

            self.reference_limiter_valid = True
            return

        dt = (
            now_sec
            - self.reference_limiter_last_time_sec
        )

        dt_max = abs(
            float(
                self.get_parameter(
                    'reference_limiter_dt_max_sec'
                ).value
            )
        )

        #
        # Reject unusable dt values.
        #
        if not math.isfinite(dt):
            return

        if dt <= 1.0e-6:
            return

        if (
            dt_max > 0.0
            and dt > dt_max
        ):
            dt = dt_max

        velocity_limit = abs(
            float(
                self.get_parameter(
                    'reference_velocity_limit_rad_s'
                ).value
            )
        )

        acceleration_limit = abs(
            float(
                self.get_parameter(
                    'reference_acceleration_limit_rad_s2'
                ).value
            )
        )

        new_positions = {}
        new_velocities = {}
        new_accelerations = {}

        for joint_name in self.command_joints:

            target_position = float(
                self.q_reference[
                    joint_name
                ]
            )

            previous_position = float(
                self.limited_reference_positions[
                    joint_name
                ]
            )

            previous_velocity = float(
                self.limited_reference_velocities[
                    joint_name
                ]
            )

            if not (
                math.isfinite(target_position)
                and math.isfinite(previous_position)
                and math.isfinite(previous_velocity)
            ):
                return

            position_error = (
                target_position
                - previous_position
            )

            requested_velocity = (
                position_error
                / dt
            )

            velocity_limited = (
                requested_velocity
            )

            if velocity_limit > 0.0:

                velocity_limited = max(
                    -velocity_limit,
                    min(
                        velocity_limit,
                        requested_velocity,
                    ),
                )

            if (
                abs(
                    velocity_limited
                    - requested_velocity
                )
                > 1.0e-12
            ):
                self.reference_velocity_saturated = True

                self.reference_velocity_saturated_joints.append(
                    joint_name
                )

            requested_acceleration = (
                velocity_limited
                - previous_velocity
            ) / dt

            acceleration_limited = (
                requested_acceleration
            )

            if acceleration_limit > 0.0:

                acceleration_limited = max(
                    -acceleration_limit,
                    min(
                        acceleration_limit,
                        requested_acceleration,
                    ),
                )

            if (
                abs(
                    acceleration_limited
                    - requested_acceleration
                )
                > 1.0e-12
            ):
                self.reference_acceleration_saturated = True

                self.reference_acceleration_saturated_joints.append(
                    joint_name
                )

            new_velocity = (
                previous_velocity
                + acceleration_limited
                * dt
            )

            #
            # Keep the final velocity inside the configured
            # velocity envelope as a defensive second check.
            #
            if velocity_limit > 0.0:

                new_velocity = max(
                    -velocity_limit,
                    min(
                        velocity_limit,
                        new_velocity,
                    ),
                )

            new_position = (
                previous_position
                + new_velocity
                * dt
            )

            #
            # Prevent overshoot past target.
            #
            if position_error > 0.0:

                if new_position > target_position:

                    new_position = target_position

                    new_velocity = (
                        target_position
                        - previous_position
                    ) / dt

                    acceleration_limited = (
                        new_velocity
                        - previous_velocity
                    ) / dt

            elif position_error < 0.0:

                if new_position < target_position:

                    new_position = target_position

                    new_velocity = (
                        target_position
                        - previous_position
                    ) / dt

                    acceleration_limited = (
                        new_velocity
                        - previous_velocity
                    ) / dt

            else:

                new_position = target_position

                #
                # Allow acceleration limiter to bring residual
                # velocity toward zero rather than introducing
                # a position step.
                #
                if abs(previous_velocity) < 1.0e-12:
                    new_velocity = 0.0
                    acceleration_limited = 0.0

            if not (
                math.isfinite(new_position)
                and math.isfinite(new_velocity)
                and math.isfinite(acceleration_limited)
            ):
                return

            new_positions[
                joint_name
            ] = new_position

            new_velocities[
                joint_name
            ] = new_velocity

            new_accelerations[
                joint_name
            ] = acceleration_limited

        self.limited_reference_positions = (
            new_positions
        )

        self.limited_reference_velocities = (
            new_velocities
        )

        self.limited_reference_accelerations = (
            new_accelerations
        )

        self.reference_limiter_last_time_sec = now_sec

        self.q_reference = dict(
            self.limited_reference_positions
        )

        if self.limited_reference_velocities:

            self.reference_max_abs_velocity_rad_s = max(
                abs(
                    float(value)
                )
                for value
                in self.limited_reference_velocities.values()
            )

        if self.limited_reference_accelerations:

            self.reference_max_abs_acceleration_rad_s2 = max(
                abs(
                    float(value)
                )
                for value
                in self.limited_reference_accelerations.values()
            )

        self.reference_limiter_valid = True


    def update_23_joint_reference_generator(self):

        self.generated_reference_positions = []
        self.generated_reference_velocities = []
        self.generated_reference_accelerations = []

        self.reference_generator_valid = False
        self.reference_generator_error = 'NOT_GENERATED'
        self.reference_generator_joint_count = 0

        if not self.reference_limiter_valid:
            self.reference_generator_error = (
                'REFERENCE_LIMITER_INVALID'
            )
            return

        if len(self.command_joints) != 23:
            self.reference_generator_error = (
                'COMMAND_JOINT_COUNT_NOT_23'
            )
            return

        #
        # State-only wrists must never become command joints.
        #
        forbidden_command_joints = {
            'left_wrist_yaw_joint',
            'right_wrist_yaw_joint',
        }

        if any(
            joint_name in forbidden_command_joints
            for joint_name in self.command_joints
        ):
            self.reference_generator_error = (
                'STATE_ONLY_WRIST_IN_COMMAND_SET'
            )
            return

        positions = []
        velocities = []
        accelerations = []

        for joint_name in self.command_joints:

            if joint_name not in self.limited_reference_positions:
                self.reference_generator_error = (
                    'MISSING_POSITION:' + joint_name
                )
                return

            if joint_name not in self.limited_reference_velocities:
                self.reference_generator_error = (
                    'MISSING_VELOCITY:' + joint_name
                )
                return

            if joint_name not in self.limited_reference_accelerations:
                self.reference_generator_error = (
                    'MISSING_ACCELERATION:' + joint_name
                )
                return

            position = float(
                self.limited_reference_positions[
                    joint_name
                ]
            )

            velocity = float(
                self.limited_reference_velocities[
                    joint_name
                ]
            )

            acceleration = float(
                self.limited_reference_accelerations[
                    joint_name
                ]
            )

            if not math.isfinite(position):
                self.reference_generator_error = (
                    'NONFINITE_POSITION:' + joint_name
                )
                return

            if not math.isfinite(velocity):
                self.reference_generator_error = (
                    'NONFINITE_VELOCITY:' + joint_name
                )
                return

            if not math.isfinite(acceleration):
                self.reference_generator_error = (
                    'NONFINITE_ACCELERATION:' + joint_name
                )
                return

            positions.append(
                position
            )

            velocities.append(
                velocity
            )

            accelerations.append(
                acceleration
            )

        self.generated_reference_positions = positions
        self.generated_reference_velocities = velocities
        self.generated_reference_accelerations = accelerations

        self.reference_generator_joint_count = len(
            positions
        )

        self.reference_generator_valid = (
            self.reference_generator_joint_count == 23
            and len(velocities) == 23
            and len(accelerations) == 23
        )

        if not self.reference_generator_valid:
            self.reference_generator_error = (
                'REFERENCE_VECTOR_SIZE_INVALID'
            )
            return

        self.reference_generator_error = 'OK'


    def update_balance_diagnostics(
        self,
        joint_valid: bool,
        imu_valid: bool,
        contact_valid: bool,
    ):

        self.balance_diagnostic_level = 'UNKNOWN'
        self.balance_diagnostic_reason = 'NOT_EVALUATED'

        self.balance_diagnostic_ok = False

        self.balance_diagnostic_warnings = []
        self.balance_diagnostic_errors = []

        #
        # Required-input health
        #
        if not joint_valid:
            self.balance_diagnostic_errors.append(
                'JOINT_STATE_INVALID'
            )

        if not imu_valid:
            self.balance_diagnostic_errors.append(
                'IMU_INVALID'
            )

        if not contact_valid:
            self.balance_diagnostic_errors.append(
                'CONTACT_INVALID'
            )

        #
        # State-machine health
        #
        if self.balance_state == BALANCE_STATE_FAULT:
            self.balance_diagnostic_errors.append(
                'BALANCE_STATE_FAULT'
            )

        #
        # Internal pipeline health
        #
        if self.initialized:

            if not self.balance_allocation_valid:
                self.balance_diagnostic_errors.append(
                    'BALANCE_ALLOCATION_INVALID'
                )

            if not self.candidate_position_envelope_valid:
                self.balance_diagnostic_errors.append(
                    'POSITION_ENVELOPE_INVALID'
                )

            if not self.reference_limiter_valid:
                self.balance_diagnostic_errors.append(
                    'REFERENCE_LIMITER_INVALID'
                )

            if not self.reference_generator_valid:
                self.balance_diagnostic_errors.append(
                    'REFERENCE_GENERATOR_INVALID'
                )

            if not self.candidate_message_valid:
                self.balance_diagnostic_errors.append(
                    'CANDIDATE_MESSAGE_INVALID'
                )

        #
        # Saturation is diagnostic WARNING, not authorization.
        #
        if self.final_correction_saturated:
            self.balance_diagnostic_warnings.append(
                'FINAL_POSITION_CORRECTION_SATURATED'
            )

        if self.reference_velocity_saturated:
            self.balance_diagnostic_warnings.append(
                'REFERENCE_VELOCITY_SATURATED'
            )

        if self.reference_acceleration_saturated:
            self.balance_diagnostic_warnings.append(
                'REFERENCE_ACCELERATION_SATURATED'
            )

        if self.roll_control_output_saturated:
            self.balance_diagnostic_warnings.append(
                'ROLL_CONTROLLER_SATURATED'
            )

        if self.pitch_control_output_saturated:
            self.balance_diagnostic_warnings.append(
                'PITCH_CONTROLLER_SATURATED'
            )

        if self.combined_control_saturated:
            self.balance_diagnostic_warnings.append(
                'COMBINED_CONTROLLER_SATURATED'
            )

        self.balance_diagnostic_warning_count = len(
            self.balance_diagnostic_warnings
        )

        self.balance_diagnostic_error_count = len(
            self.balance_diagnostic_errors
        )

        #
        # Overall level
        #
        if self.balance_diagnostic_error_count > 0:

            self.balance_diagnostic_level = 'ERROR'

            self.balance_diagnostic_reason = (
                self.balance_diagnostic_errors[0]
            )

            self.balance_diagnostic_ok = False

            return

        if self.balance_diagnostic_warning_count > 0:

            self.balance_diagnostic_level = 'WARN'

            self.balance_diagnostic_reason = (
                self.balance_diagnostic_warnings[0]
            )

            self.balance_diagnostic_ok = True

            return

        self.balance_diagnostic_level = 'OK'
        self.balance_diagnostic_reason = 'OK'
        self.balance_diagnostic_ok = True


    def update_command_source_arbitration_status(self):

        self.command_source_available = False
        self.command_source_eligible = False
        self.command_source_selected = False
        self.command_source_reason = 'NOT_EVALUATED'

        enabled = bool(
            self.get_parameter(
                'command_source_arbitration_enabled'
            ).value
        )

        requested_selected = bool(
            self.get_parameter(
                'command_source_selected'
            ).value
        )

        if not enabled:
            self.command_source_reason = (
                'ARBITRATION_DISABLED'
            )
            return

        #
        # Candidate source exists only when the entire
        # reference/message pipeline is healthy.
        #
        self.command_source_available = bool(
            self.initialized
            and self.reference_generator_valid
            and self.candidate_message_valid
        )

        if not self.command_source_available:
            self.command_source_reason = (
                'CANDIDATE_NOT_AVAILABLE'
            )
            return

        #
        # Standing balance can only be considered eligible
        # while the state machine is HOLD or ACTIVE.
        #
        self.command_source_eligible = bool(
            self.balance_state in (
                BALANCE_STATE_HOLD,
                BALANCE_STATE_ACTIVE,
            )
            and self.joint_limit_interlock_authorized
        )

        if not self.command_source_eligible:

            if not self.joint_limit_interlock_authorized:
                self.command_source_reason = (
                    'JOINT_LIMIT_INTERLOCK_BLOCKED'
                )
            else:
                self.command_source_reason = (
                    'BALANCE_STATE_NOT_ELIGIBLE'
                )

            return

        #
        # Explicit source selection only.
        #
        current_selected = bool(
            requested_selected
        )

        #
        # Rising edge means this source is taking ownership.
        #
        if (
            current_selected
            and not self.previous_command_source_selected
        ):
            self.source_transfer_pending = True
            self.source_transfer_reason = (
                'SOURCE_SELECTION_RISING_EDGE'
            )

        self.command_source_selected = (
            current_selected
        )

        self.previous_command_source_selected = (
            current_selected
        )

        if self.command_source_selected:
            self.command_source_reason = 'SELECTED'
        else:
            self.command_source_reason = 'AVAILABLE_NOT_SELECTED'


    def joint_limit_status_callback(self, msg):

        self.joint_limit_status_received = True
        self.joint_limit_status_valid = False
        self.joint_limit_status_reason = 'INVALID_MESSAGE'

        now_sec = (
            self.get_clock().now().nanoseconds
            * 1.0e-9
        )

        self.joint_limit_status_last_time_sec = (
            now_sec
        )

        try:
            data = json.loads(
                msg.data
            )
        except Exception:
            self.joint_limit_status_name = 'INVALID'
            self.joint_limit_status_reason = (
                'JSON_DECODE_ERROR'
            )
            return

        status_name = str(
            data.get(
                'limit_status_name',
                'UNKNOWN',
            )
        ).upper()

        valid_names = {
            'UNKNOWN',
            'OK',
            'WARNING',
            'VIOLATION',
            'INVALID',
        }

        if status_name not in valid_names:
            self.joint_limit_status_name = 'INVALID'
            self.joint_limit_status_reason = (
                'UNKNOWN_STATUS_NAME'
            )
            return

        self.joint_limit_status_name = (
            status_name
        )

        self.joint_limit_status_valid = True
        self.joint_limit_status_reason = 'OK'


    def update_joint_limit_interlock(self):

        self.joint_limit_interlock_authorized = False
        self.joint_limit_interlock_reason = (
            'NOT_AUTHORIZED'
        )

        enabled = bool(
            self.get_parameter(
                'joint_limit_interlock_enabled'
            ).value
        )

        if not enabled:
            self.joint_limit_interlock_reason = (
                'INTERLOCK_DISABLED'
            )
            return

        if not self.joint_limit_status_received:
            self.joint_limit_interlock_reason = (
                'STATUS_NOT_RECEIVED'
            )
            return

        if not self.joint_limit_status_valid:
            self.joint_limit_interlock_reason = (
                'STATUS_INVALID'
            )
            return

        if (
            self.joint_limit_status_last_time_sec
            is None
        ):
            self.joint_limit_interlock_reason = (
                'STATUS_TIMESTAMP_MISSING'
            )
            return

        now_sec = (
            self.get_clock().now().nanoseconds
            * 1.0e-9
        )

        age_sec = (
            now_sec
            - self.joint_limit_status_last_time_sec
        )

        self.joint_limit_status_age_sec = (
            age_sec
        )

        timeout_sec = float(
            self.get_parameter(
                'joint_limit_status_timeout_sec'
            ).value
        )

        if (
            not math.isfinite(age_sec)
            or age_sec < 0.0
            or age_sec > timeout_sec
        ):
            self.joint_limit_interlock_reason = (
                'STATUS_STALE'
            )
            return

        #
        # JOINT_LIMIT_ONLY software authorization.
        #
        if self.joint_limit_status_name != 'OK':
            self.joint_limit_interlock_reason = (
                'JOINT_LIMIT_'
                + self.joint_limit_status_name
            )
            return

        self.joint_limit_interlock_authorized = True
        self.joint_limit_interlock_reason = (
            'JOINT_LIMIT_OK'
        )


    def update_static_standing_qualification(self):

        ready = bool(
            self.balance_state == BALANCE_STATE_ACTIVE
            and self.command_source_selected
            and self.command_source_available
            and self.command_source_eligible
            and self.joint_limit_interlock_authorized
            and self.reference_limiter_valid
            and self.reference_generator_valid
            and self.candidate_message_valid
            and self.candidate_position_envelope_valid
            and self.balance_diagnostic_level == 'OK'
        )

        #
        # Leaving qualification conditions.
        #
        if not ready:

            #
            # Only an actually-running, incomplete test is aborted.
            # A completed PASS/FAIL result must remain latched.
            #
            if (
                self.static_qualification_active
                and not self.static_qualification_complete
            ):
                self.static_qualification_active = False
                self.static_qualification_complete = True
                self.static_qualification_pass = False
                self.static_qualification_reason = (
                    'QUALIFICATION_ABORTED'
                )

            #
            # Re-arm for the next not-ready -> ready transition.
            #
            self.static_qualification_ready_previous = False

            return

        #
        # Start only on a rising edge of qualification readiness.
        #
        if not self.static_qualification_ready_previous:

            now_sec = (
                self.get_clock().now().nanoseconds
                * 1.0e-9
            )

            self.static_qualification_active = True
            self.static_qualification_complete = False
            self.static_qualification_pass = False

            self.static_qualification_start_time_sec = (
                now_sec
            )

            self.static_qualification_elapsed_sec = 0.0

            self.static_qualification_reason = 'RUNNING'

            self.static_qualification_max_abs_roll_error_rad = 0.0
            self.static_qualification_max_abs_pitch_error_rad = 0.0
            self.static_qualification_max_combined_correction_rad = 0.0
            self.static_qualification_max_joint_correction_rad = 0.0
            self.static_qualification_max_reference_velocity_rad_s = 0.0
            self.static_qualification_max_reference_acceleration_rad_s2 = 0.0

            self.static_qualification_ready_previous = True

        #
        # A completed result stays latched while readiness remains true.
        #
        if self.static_qualification_complete:
            return

        if not self.static_qualification_active:
            return

        now_sec = (
            self.get_clock().now().nanoseconds
            * 1.0e-9
        )

        self.static_qualification_elapsed_sec = (
            now_sec
            - self.static_qualification_start_time_sec
        )

        abs_roll = abs(
            float(
                self.roll_error_filtered_rad
            )
        )

        abs_pitch = abs(
            float(
                self.pitch_error_filtered_rad
            )
        )

        combined_correction = math.hypot(
            float(
                self.combined_roll_output_rad
            ),
            float(
                self.combined_pitch_output_rad
            ),
        )

        joint_correction = abs(
            float(
                self.final_max_abs_correction_rad
            )
        )

        reference_velocity = abs(
            float(
                self.reference_max_abs_velocity_rad_s
            )
        )

        reference_acceleration = abs(
            float(
                self.reference_max_abs_acceleration_rad_s2
            )
        )

        self.static_qualification_max_abs_roll_error_rad = max(
            self.static_qualification_max_abs_roll_error_rad,
            abs_roll,
        )

        self.static_qualification_max_abs_pitch_error_rad = max(
            self.static_qualification_max_abs_pitch_error_rad,
            abs_pitch,
        )

        self.static_qualification_max_combined_correction_rad = max(
            self.static_qualification_max_combined_correction_rad,
            combined_correction,
        )

        self.static_qualification_max_joint_correction_rad = max(
            self.static_qualification_max_joint_correction_rad,
            joint_correction,
        )

        self.static_qualification_max_reference_velocity_rad_s = max(
            self.static_qualification_max_reference_velocity_rad_s,
            reference_velocity,
        )

        self.static_qualification_max_reference_acceleration_rad_s2 = max(
            self.static_qualification_max_reference_acceleration_rad_s2,
            reference_acceleration,
        )

        roll_limit = float(
            self.get_parameter(
                'static_roll_error_limit_rad'
            ).value
        )

        pitch_limit = float(
            self.get_parameter(
                'static_pitch_error_limit_rad'
            ).value
        )

        combined_limit = float(
            self.get_parameter(
                'static_combined_correction_limit_rad'
            ).value
        )

        joint_limit = float(
            self.get_parameter(
                'static_joint_correction_limit_rad'
            ).value
        )

        velocity_limit = float(
            self.get_parameter(
                'static_reference_velocity_limit_rad_s'
            ).value
        )

        acceleration_limit = float(
            self.get_parameter(
                'static_reference_acceleration_limit_rad_s2'
            ).value
        )

        if abs_roll > roll_limit:
            self.static_qualification_active = False
            self.static_qualification_complete = True
            self.static_qualification_pass = False
            self.static_qualification_reason = (
                'ROLL_ERROR_LIMIT_EXCEEDED'
            )
            return

        if abs_pitch > pitch_limit:
            self.static_qualification_active = False
            self.static_qualification_complete = True
            self.static_qualification_pass = False
            self.static_qualification_reason = (
                'PITCH_ERROR_LIMIT_EXCEEDED'
            )
            return

        if combined_correction > combined_limit:
            self.static_qualification_active = False
            self.static_qualification_complete = True
            self.static_qualification_pass = False
            self.static_qualification_reason = (
                'COMBINED_CORRECTION_LIMIT_EXCEEDED'
            )
            return

        if joint_correction > joint_limit:
            self.static_qualification_active = False
            self.static_qualification_complete = True
            self.static_qualification_pass = False
            self.static_qualification_reason = (
                'JOINT_CORRECTION_LIMIT_EXCEEDED'
            )
            return

        if reference_velocity > velocity_limit:
            self.static_qualification_active = False
            self.static_qualification_complete = True
            self.static_qualification_pass = False
            self.static_qualification_reason = (
                'REFERENCE_VELOCITY_LIMIT_EXCEEDED'
            )
            return

        if reference_acceleration > acceleration_limit:
            self.static_qualification_active = False
            self.static_qualification_complete = True
            self.static_qualification_pass = False
            self.static_qualification_reason = (
                'REFERENCE_ACCELERATION_LIMIT_EXCEEDED'
            )
            return

        duration = float(
            self.get_parameter(
                'static_qualification_duration_sec'
            ).value
        )

        if (
            self.static_qualification_elapsed_sec
            >= duration
        ):
            self.static_qualification_active = False
            self.static_qualification_complete = True
            self.static_qualification_pass = True
            self.static_qualification_reason = 'PASS'

    def update_positive_roll_test(self):

        if not self.positive_roll_test_active:
            return

        if self.balance_state != BALANCE_STATE_ACTIVE:
            self.positive_roll_test_active = False
            self.positive_roll_test_complete = True
            self.positive_roll_test_pass = False
            self.positive_roll_test_reason = (
                'BALANCE_NOT_ACTIVE'
            )
            return

        now_sec = (
            self.get_clock().now().nanoseconds
            * 1.0e-9
        )

        if self.positive_roll_test_start_time_sec is None:
            self.positive_roll_test_start_time_sec = (
                now_sec
            )

        self.positive_roll_test_elapsed_sec = (
            now_sec
            - self.positive_roll_test_start_time_sec
        )

        roll_error = float(
            self.roll_error_raw_rad
        )

        roll_control = float(
            self.roll_control_output_rad
        )

        self.positive_roll_test_peak_error_rad = max(
            self.positive_roll_test_peak_error_rad,
            abs(roll_error),
        )

        self.positive_roll_test_peak_control_rad = max(
            self.positive_roll_test_peak_control_rad,
            abs(roll_control),
        )

        detection_limit = float(
            self.get_parameter(
                'positive_roll_test_detection_error_rad'
            ).value
        )

        #
        # Positive physical pelvis roll:
        #
        #   measured_roll > roll_reference
        #
        # therefore:
        #
        #   error = reference - measured < 0
        #
        # Require a meaningful magnitude so numerical
        # noise at nominal standing cannot trigger the test.
        #
        if roll_error <= -detection_limit:

            self.positive_roll_test_disturbance_detected = (
                True
            )

            self.positive_roll_test_initial_error_sign_ok = (
                True
            )

        #
        # Once a real positive-roll disturbance has been
        # detected, the roll controller should command in
        # the negative error direction.
        #
        if (
            self.positive_roll_test_disturbance_detected
            and roll_control < 0.0
        ):
            self.positive_roll_test_control_sign_ok = True

        recovery_limit = float(
            self.get_parameter(
                'positive_roll_test_recovery_error_rad'
            ).value
        )

        #
        # Recovery is valid only AFTER:
        #
        # 1. a real disturbance was detected,
        # 2. error sign was correct,
        # 3. controller sign was correct.
        #
        if (
            self.positive_roll_test_disturbance_detected
            and self.positive_roll_test_initial_error_sign_ok
            and self.positive_roll_test_control_sign_ok
            and abs(roll_error) <= recovery_limit
        ):

            self.positive_roll_test_recovered = True

            self.positive_roll_test_active = False
            self.positive_roll_test_complete = True
            self.positive_roll_test_pass = True
            self.positive_roll_test_reason = 'PASS'

            return

        timeout_sec = float(
            self.get_parameter(
                'positive_roll_test_timeout_sec'
            ).value
        )

        if (
            self.positive_roll_test_elapsed_sec
            > timeout_sec
        ):

            self.positive_roll_test_active = False
            self.positive_roll_test_complete = True
            self.positive_roll_test_pass = False

            if not self.positive_roll_test_disturbance_detected:
                self.positive_roll_test_reason = (
                    'DISTURBANCE_NOT_DETECTED'
                )

            elif not self.positive_roll_test_control_sign_ok:
                self.positive_roll_test_reason = (
                    'CONTROL_SIGN_NOT_CONFIRMED'
                )

            else:
                self.positive_roll_test_reason = (
                    'RECOVERY_TIMEOUT'
                )


    def update_bumpless_source_transfer(self):

        if not self.source_transfer_pending:
            return

        self.source_transfer_initialized = False
        self.source_transfer_max_position_jump_rad = 0.0

        #
        # Fail closed if the measured command-joint map does
        # not exist. Never crash the balance node.
        #
        measured_map = getattr(
            self,
            'q_actual',
            None,
        )

        if not isinstance(measured_map, dict):
            self.source_transfer_reason = (
                'Q_ACTUAL_NOT_AVAILABLE'
            )
            return

        if not measured_map:
            self.source_transfer_reason = (
                'Q_ACTUAL_EMPTY'
            )
            return

        for joint_name in self.command_joints:

            if joint_name not in measured_map:
                self.source_transfer_reason = (
                    'Q_ACTUAL_MISSING:' + joint_name
                )
                return

            measured_value = float(
                measured_map[
                    joint_name
                ]
            )

            if not math.isfinite(
                measured_value
            ):
                self.source_transfer_reason = (
                    'Q_ACTUAL_NONFINITE:' + joint_name
                )
                return

        jumps = []

        for joint_name in self.command_joints:

            measured = float(
                measured_map[
                    joint_name
                ]
            )

            previous = float(
                self.limited_reference_positions.get(
                    joint_name,
                    measured,
                )
            )

            jumps.append(
                abs(
                    measured
                    - previous
                )
            )

        if jumps:
            self.source_transfer_max_position_jump_rad = max(
                jumps
            )

        #
        # Re-seed the standing reference at the measured pose.
        #
        self.q_nominal = {
            joint_name:
                float(
                    measured_map[
                        joint_name
                    ]
                )
            for joint_name
            in self.command_joints
        }

        self.q_reference = dict(
            self.q_nominal
        )

        self.limited_reference_positions = dict(
            self.q_nominal
        )

        self.limited_reference_velocities = {
            joint_name: 0.0
            for joint_name
            in self.command_joints
        }

        self.limited_reference_accelerations = {
            joint_name: 0.0
            for joint_name
            in self.command_joints
        }

        #
        # Orientation reference reset is also guarded.
        #
        current_roll = getattr(
            self,
            'roll_rad',
            None,
        )

        current_pitch = getattr(
            self,
            'pitch_rad',
            None,
        )

        if (
            current_roll is not None
            and current_pitch is not None
        ):

            current_roll = float(
                current_roll
            )

            current_pitch = float(
                current_pitch
            )

            if (
                math.isfinite(current_roll)
                and math.isfinite(current_pitch)
            ):
                self.roll_reference_rad = (
                    current_roll
                )

                self.pitch_reference_rad = (
                    current_pitch
                )

        self.reference_limiter_initialized = True

        self.reference_limiter_last_time_sec = (
            self.get_clock().now().nanoseconds
            * 1.0e-9
        )

        self.source_transfer_initialized = True
        self.source_transfer_pending = False

        self.source_transfer_count += 1

        self.source_transfer_reason = (
            'TRANSFER_COMPLETE'
        )


    def set_balance_state(
        self,
        new_state: str,
        reason: str,
    ):

        valid_states = {
            BALANCE_STATE_INIT,
            BALANCE_STATE_HOLD,
            BALANCE_STATE_ACTIVE,
            BALANCE_STATE_FAULT,
        }

        if new_state not in valid_states:
            return

        if new_state == self.balance_state:
            self.balance_state_reason = reason
            return

        self.previous_balance_state = (
            self.balance_state
        )

        self.balance_state = new_state
        self.balance_state_reason = reason

        self.balance_state_transition_count += 1

        self.get_logger().info(
            'Balance state transition: '
            f'{self.previous_balance_state} '
            f'-> {self.balance_state} '
            f'({reason})'
        )

    def update_balance_state_machine(
        self,
        joint_valid: bool,
        imu_valid: bool,
        contact_valid: bool,
    ):

        all_inputs_valid = (
            joint_valid
            and imu_valid
            and contact_valid
        )

        #
        # INIT
        #
        if self.balance_state == BALANCE_STATE_INIT:

            if (
                all_inputs_valid
                and self.initialized
            ):
                self.set_balance_state(
                    BALANCE_STATE_HOLD,
                    'INITIALIZATION_COMPLETE',
                )

            return

        #
        # Any runtime input failure while initialized
        # forces balance logic into FAULT.
        #
        if not all_inputs_valid:

            self.fault_latched = True

            self.set_balance_state(
                BALANCE_STATE_FAULT,
                'REQUIRED_INPUT_INVALID',
            )

            return

        #
        # FAULT
        #
        if self.balance_state == BALANCE_STATE_FAULT:

            automatic_recovery = bool(
                self.get_parameter(
                    'automatic_fault_recovery'
                ).value
            )

            if (
                automatic_recovery
                and all_inputs_valid
                and self.initialized
            ):
                self.fault_latched = False

                self.set_balance_state(
                    BALANCE_STATE_HOLD,
                    'FAULT_RECOVERED',
                )

            return

        #
        # Determine whether ACTIVE is requested.
        #
        self.balance_requested = bool(
            self.get_parameter(
                'enable_balance'
            ).value
        )

        #
        # HOLD
        #
        if self.balance_state == BALANCE_STATE_HOLD:

            if not self.balance_requested:
                return

            allow_active = bool(
                self.get_parameter(
                    'allow_active_state'
                ).value
            )

            if not allow_active:
                return

            require_double_support = bool(
                self.get_parameter(
                    'active_require_double_support'
                ).value
            )

            if (
                require_double_support
                and not (
                    self.left_contact
                    and self.right_contact
                )
            ):
                return

            self.set_balance_state(
                BALANCE_STATE_ACTIVE,
                'BALANCE_REQUESTED',
            )

            return

        #
        # ACTIVE
        #
        if self.balance_state == BALANCE_STATE_ACTIVE:

            if not self.balance_requested:

                self.set_balance_state(
                    BALANCE_STATE_HOLD,
                    'BALANCE_DISABLED',
                )

                return

            require_double_support = bool(
                self.get_parameter(
                    'active_require_double_support'
                ).value
            )

            if (
                require_double_support
                and not (
                    self.left_contact
                    and self.right_contact
                )
            ):
                self.set_balance_state(
                    BALANCE_STATE_HOLD,
                    'DOUBLE_SUPPORT_LOST',
                )


    def try_initialize_nominal_reference(
        self,
        joint_valid: bool,
        imu_valid: bool,
        contact_valid: bool,
    ):

        if self.initialized:
            return

        if not joint_valid:
            self.initialization_reason = (
                'WAITING_FOR_JOINT_STATE'
            )
            return

        if not imu_valid:
            self.initialization_reason = (
                'WAITING_FOR_IMU'
            )
            return

        if not contact_valid:
            self.initialization_reason = (
                'WAITING_FOR_CONTACT'
            )
            return

        require_double_support = bool(
            self.get_parameter(
                'initialization_require_double_support'
            ).value
        )

        if require_double_support:

            if not (
                self.left_contact
                and self.right_contact
            ):
                self.initialization_reason = (
                    'WAITING_FOR_DOUBLE_SUPPORT'
                )
                return

        require_stationary = bool(
            self.get_parameter(
                'initialization_require_stationary'
            ).value
        )

        if (
            require_stationary
            and not self.pelvis_stationary
        ):
            self.initialization_reason = (
                'WAITING_FOR_STATIONARY_PELVIS'
            )
            return

        minimum_confidence = float(
            self.get_parameter(
                'initialization_minimum_contact_confidence'
            ).value
        )

        if (
            self.left_contact_confidence
            < minimum_confidence
            or self.right_contact_confidence
            < minimum_confidence
        ):
            self.initialization_reason = (
                'WAITING_FOR_CONTACT_CONFIDENCE'
            )
            return

        #
        # Freeze nominal measured standing pose.
        #
        self.q_nominal = dict(
            self.q_actual
        )

        self.q_reference = dict(
            self.q_nominal
        )

        #
        # Freeze actual measured standing pelvis orientation.
        #
        self.roll_reference = float(
            self.roll
        )

        self.pitch_reference = float(
            self.pitch
        )

        self.nominal_reference_initialized = True
        self.orientation_reference_initialized = True

        self.initialized = True

        self.initialization_reason = 'OK'

        self.get_logger().info(
            'Bumpless standing reference initialized: '
            'q_nominal := q_actual, '
            'roll_ref := roll_actual, '
            'pitch_ref := pitch_actual'
        )


    def publish_candidate(self):

        self.candidate_message_valid = False
        self.candidate_message_error = 'NOT_BUILT'

        self.candidate_message_joint_count = 0
        self.candidate_message_point_count = 0

        self.candidate_message_position_count = 0
        self.candidate_message_velocity_count = 0
        self.candidate_message_acceleration_count = 0
        self.candidate_message_effort_count = 0

        self.candidate_message_time_from_start_sec = 0.0

        #
        # Candidate publication is fail-closed.
        #
        if not self.initialized:
            self.candidate_message_error = (
                'NODE_NOT_INITIALIZED'
            )
            return

        if not self.reference_generator_valid:
            self.candidate_message_error = (
                'REFERENCE_GENERATOR_INVALID'
            )
            return

        if len(self.command_joints) != 23:
            self.candidate_message_error = (
                'COMMAND_JOINT_COUNT_NOT_23'
            )
            return

        if len(self.generated_reference_positions) != 23:
            self.candidate_message_error = (
                'POSITION_COUNT_NOT_23'
            )
            return

        if len(self.generated_reference_velocities) != 23:
            self.candidate_message_error = (
                'VELOCITY_COUNT_NOT_23'
            )
            return

        if len(self.generated_reference_accelerations) != 23:
            self.candidate_message_error = (
                'ACCELERATION_COUNT_NOT_23'
            )
            return

        #
        # Validate finite numeric vectors.
        #
        for value in self.generated_reference_positions:
            if not math.isfinite(float(value)):
                self.candidate_message_error = (
                    'NONFINITE_POSITION'
                )
                return

        for value in self.generated_reference_velocities:
            if not math.isfinite(float(value)):
                self.candidate_message_error = (
                    'NONFINITE_VELOCITY'
                )
                return

        for value in self.generated_reference_accelerations:
            if not math.isfinite(float(value)):
                self.candidate_message_error = (
                    'NONFINITE_ACCELERATION'
                )
                return

        duration = float(
            self.get_parameter(
                'candidate_time_from_start_sec'
            ).value
        )

        if (
            not math.isfinite(duration)
            or duration <= 0.0
        ):
            self.candidate_message_error = (
                'INVALID_TIME_FROM_START'
            )
            return

        msg = JointTrajectory()

        msg.joint_names = list(
            self.command_joints
        )

        point = JointTrajectoryPoint()

        point.positions = list(
            self.generated_reference_positions
        )

        point.velocities = list(
            self.generated_reference_velocities
        )

        point.accelerations = list(
            self.generated_reference_accelerations
        )

        #
        # Standing balance is position-based.
        # No effort command is generated.
        #
        point.effort = []

        sec = int(duration)

        nanosec = int(
            round(
                (duration - sec)
                * 1.0e9
            )
        )

        #
        # Normalize any rounding overflow.
        #
        if nanosec >= 1000000000:
            sec += 1
            nanosec -= 1000000000

        point.time_from_start.sec = sec
        point.time_from_start.nanosec = nanosec

        msg.points.append(point)

        #
        # Final message contract checks.
        #
        self.candidate_message_joint_count = len(
            msg.joint_names
        )

        self.candidate_message_point_count = len(
            msg.points
        )

        self.candidate_message_position_count = len(
            point.positions
        )

        self.candidate_message_velocity_count = len(
            point.velocities
        )

        self.candidate_message_acceleration_count = len(
            point.accelerations
        )

        self.candidate_message_effort_count = len(
            point.effort
        )

        self.candidate_message_time_from_start_sec = (
            float(
                point.time_from_start.sec
            )
            +
            float(
                point.time_from_start.nanosec
            )
            * 1.0e-9
        )

        self.candidate_message_valid = (
            self.candidate_message_joint_count == 23
            and self.candidate_message_point_count == 1
            and self.candidate_message_position_count == 23
            and self.candidate_message_velocity_count == 23
            and self.candidate_message_acceleration_count == 23
            and self.candidate_message_effort_count == 0
            and self.candidate_message_time_from_start_sec > 0.0
        )

        if not self.candidate_message_valid:
            self.candidate_message_error = (
                'MESSAGE_CONTRACT_INVALID'
            )
            return

        self.candidate_message_error = 'OK'

        self.candidate_pub.publish(
            msg
        )

    def publish_status(
        self,
        joint_valid: bool,
        imu_valid: bool,
        contact_valid: bool,
    ):

        status = {
            'schema': 1,

            'mode':
                self.balance_state,

            'previous_mode':
                self.previous_balance_state,

            'balance_enabled':
                bool(
                    self.balance_state
                    == BALANCE_STATE_ACTIVE
                ),

            'balance_requested':
                self.balance_requested,

            'balance_state_reason':
                self.balance_state_reason,

            'balance_state_transition_count':
                self.balance_state_transition_count,

            'fault_latched':
                self.fault_latched,

            'initialized':
                bool(self.initialized),

            'nominal_reference_initialized':
                self.nominal_reference_initialized,

            'orientation_reference_initialized':
                self.orientation_reference_initialized,

            'initialization_reason':
                self.initialization_reason,

            'roll_reference_rad':
                self.roll_reference,

            'pitch_reference_rad':
                self.pitch_reference,

            'roll_error_rad':
                self.roll_error_raw_rad,

            'roll_error_raw_rad':
                self.roll_error_raw_rad,

            'roll_error_filtered_rad':
                self.roll_error_filtered_rad,

            'roll_error_deg':
                math.degrees(
                    self.roll_error_raw_rad
                ),

            'roll_error_filtered_deg':
                math.degrees(
                    self.roll_error_filtered_rad
                ),

            'roll_error_deadband_rad':
                float(
                    self.get_parameter(
                        'roll_error_deadband_rad'
                    ).value
                ),

            'roll_error_limit_rad':
                float(
                    self.get_parameter(
                        'roll_error_limit_rad'
                    ).value
                ),

            'roll_error_deadband_active':
                self.roll_error_deadband_active,

            'roll_error_saturated':
                self.roll_error_saturated,

            'pitch_error_rad':
                self.pitch_error_raw_rad,

            'pitch_error_raw_rad':
                self.pitch_error_raw_rad,

            'pitch_error_filtered_rad':
                self.pitch_error_filtered_rad,

            'pitch_error_deg':
                math.degrees(
                    self.pitch_error_raw_rad
                ),

            'pitch_error_filtered_deg':
                math.degrees(
                    self.pitch_error_filtered_rad
                ),

            'pitch_error_deadband_rad':
                float(
                    self.get_parameter(
                        'pitch_error_deadband_rad'
                    ).value
                ),

            'pitch_error_limit_rad':
                float(
                    self.get_parameter(
                        'pitch_error_limit_rad'
                    ).value
                ),

            'pitch_error_deadband_active':
                self.pitch_error_deadband_active,

            'pitch_error_saturated':
                self.pitch_error_saturated,


            'roll_kp':
                float(
                    self.get_parameter(
                        'roll_kp'
                    ).value
                ),

            'roll_kd':
                float(
                    self.get_parameter(
                        'roll_kd'
                    ).value
                ),

            'roll_control_p_term_rad':
                self.roll_control_p_term_rad,

            'roll_control_d_term_rad':
                self.roll_control_d_term_rad,

            'roll_control_output_unclamped_rad':
                self.roll_control_output_unclamped_rad,

            'roll_control_output_rad':
                self.roll_control_output_rad,

            'roll_control_output_limit_rad':
                float(
                    self.get_parameter(
                        'roll_control_output_limit_rad'
                    ).value
                ),

            'roll_control_output_saturated':
                self.roll_control_output_saturated,

            'roll_control_applied_to_joints':
                False,


            'pitch_kp':
                float(
                    self.get_parameter(
                        'pitch_kp'
                    ).value
                ),

            'pitch_kd':
                float(
                    self.get_parameter(
                        'pitch_kd'
                    ).value
                ),

            'pitch_control_p_term_rad':
                self.pitch_control_p_term_rad,

            'pitch_control_d_term_rad':
                self.pitch_control_d_term_rad,

            'pitch_control_output_unclamped_rad':
                self.pitch_control_output_unclamped_rad,

            'pitch_control_output_rad':
                self.pitch_control_output_rad,

            'pitch_control_output_limit_rad':
                float(
                    self.get_parameter(
                        'pitch_control_output_limit_rad'
                    ).value
                ),

            'pitch_control_output_saturated':
                self.pitch_control_output_saturated,

            'pitch_control_applied_to_joints':
                False,


            'combined_roll_output_rad':
                self.combined_roll_output_rad,

            'combined_pitch_output_rad':
                self.combined_pitch_output_rad,

            'combined_control_norm_unclamped_rad':
                self.combined_control_norm_unclamped_rad,

            'combined_control_norm_rad':
                self.combined_control_norm_rad,

            'combined_control_limit_rad':
                float(
                    self.get_parameter(
                        'combined_control_limit_rad'
                    ).value
                ),

            'combined_control_scale':
                self.combined_control_scale,

            'combined_control_saturated':
                self.combined_control_saturated,

            'combined_control_applied_to_joints':
                False,


            'ankle_roll_strategy_enabled':
                bool(
                    self.get_parameter(
                        'ankle_roll_strategy_enabled'
                    ).value
                ),

            'ankle_roll_strategy_active':
                self.ankle_roll_strategy_active,

            'ankle_roll_gain':
                float(
                    self.get_parameter(
                        'ankle_roll_gain'
                    ).value
                ),

            'ankle_roll_correction_limit_rad':
                float(
                    self.get_parameter(
                        'ankle_roll_correction_limit_rad'
                    ).value
                ),

            'left_ankle_roll_correction_rad':
                self.left_ankle_roll_correction_rad,

            'right_ankle_roll_correction_rad':
                self.right_ankle_roll_correction_rad,

            'ankle_roll_strategy_saturated':
                self.ankle_roll_strategy_saturated,

            'ankle_roll_strategy_applied_to_candidate':
                self.ankle_roll_strategy_active,


            'ankle_pitch_strategy_enabled':
                bool(
                    self.get_parameter(
                        'ankle_pitch_strategy_enabled'
                    ).value
                ),

            'ankle_pitch_strategy_active':
                self.ankle_pitch_strategy_active,

            'ankle_pitch_gain':
                float(
                    self.get_parameter(
                        'ankle_pitch_gain'
                    ).value
                ),

            'ankle_pitch_correction_limit_rad':
                float(
                    self.get_parameter(
                        'ankle_pitch_correction_limit_rad'
                    ).value
                ),

            'left_ankle_pitch_correction_rad':
                self.left_ankle_pitch_correction_rad,

            'right_ankle_pitch_correction_rad':
                self.right_ankle_pitch_correction_rad,

            'ankle_pitch_strategy_saturated':
                self.ankle_pitch_strategy_saturated,

            'ankle_pitch_strategy_applied_to_candidate':
                self.ankle_pitch_strategy_active,


            'hip_roll_strategy_enabled':
                bool(
                    self.get_parameter(
                        'hip_roll_strategy_enabled'
                    ).value
                ),

            'hip_roll_strategy_active':
                self.hip_roll_strategy_active,

            'hip_roll_gain':
                float(
                    self.get_parameter(
                        'hip_roll_gain'
                    ).value
                ),

            'hip_roll_correction_limit_rad':
                float(
                    self.get_parameter(
                        'hip_roll_correction_limit_rad'
                    ).value
                ),

            'left_hip_roll_correction_rad':
                self.left_hip_roll_correction_rad,

            'right_hip_roll_correction_rad':
                self.right_hip_roll_correction_rad,

            'hip_roll_strategy_saturated':
                self.hip_roll_strategy_saturated,

            'hip_roll_strategy_applied_to_candidate':
                self.hip_roll_strategy_active,


            'hip_pitch_strategy_enabled':
                bool(
                    self.get_parameter(
                        'hip_pitch_strategy_enabled'
                    ).value
                ),

            'hip_pitch_strategy_active':
                self.hip_pitch_strategy_active,

            'hip_pitch_gain':
                float(
                    self.get_parameter(
                        'hip_pitch_gain'
                    ).value
                ),

            'hip_pitch_correction_limit_rad':
                float(
                    self.get_parameter(
                        'hip_pitch_correction_limit_rad'
                    ).value
                ),

            'left_hip_pitch_correction_rad':
                self.left_hip_pitch_correction_rad,

            'right_hip_pitch_correction_rad':
                self.right_hip_pitch_correction_rad,

            'hip_pitch_strategy_saturated':
                self.hip_pitch_strategy_saturated,

            'hip_pitch_strategy_applied_to_candidate':
                self.hip_pitch_strategy_active,


            'knee_compensation_enabled':
                bool(
                    self.get_parameter(
                        'knee_compensation_enabled'
                    ).value
                ),

            'knee_compensation_active':
                self.knee_compensation_active,

            'knee_pitch_gain':
                float(
                    self.get_parameter(
                        'knee_pitch_gain'
                    ).value
                ),

            'knee_correction_limit_rad':
                float(
                    self.get_parameter(
                        'knee_correction_limit_rad'
                    ).value
                ),

            'left_knee_correction_rad':
                self.left_knee_correction_rad,

            'right_knee_correction_rad':
                self.right_knee_correction_rad,

            'knee_compensation_saturated':
                self.knee_compensation_saturated,

            'knee_compensation_applied_to_candidate':
                self.knee_compensation_active,


            'balance_allocation_valid':
                self.balance_allocation_valid,

            'balance_allocation_joint_count':
                len(
                    self.balance_joint_corrections
                ),

            'balance_corrected_joint_count':
                self.balance_corrected_joint_count,

            'balance_joint_corrections':
                self.balance_joint_corrections,


            'final_balance_correction_limit_rad':
                float(
                    self.get_parameter(
                        'final_balance_correction_limit_rad'
                    ).value
                ),

            'final_correction_saturated':
                self.final_correction_saturated,

            'final_correction_saturated_joints':
                self.final_correction_saturated_joints,

            'final_limited_joint_corrections':
                self.final_limited_joint_corrections,

            'candidate_position_envelope_valid':
                self.candidate_position_envelope_valid,

            'candidate_position_nonfinite_joints':
                self.candidate_position_nonfinite_joints,

            'final_max_abs_correction_rad':
                self.final_max_abs_correction_rad,

            'absolute_joint_limit_authority':
                'JOINT_LIMIT_CHECKER',


            'reference_limiter_initialized':
                self.reference_limiter_initialized,

            'reference_limiter_valid':
                self.reference_limiter_valid,

            'reference_velocity_limit_rad_s':
                float(
                    self.get_parameter(
                        'reference_velocity_limit_rad_s'
                    ).value
                ),

            'reference_acceleration_limit_rad_s2':
                float(
                    self.get_parameter(
                        'reference_acceleration_limit_rad_s2'
                    ).value
                ),

            'reference_velocity_saturated':
                self.reference_velocity_saturated,

            'reference_velocity_saturated_joints':
                self.reference_velocity_saturated_joints,

            'reference_acceleration_saturated':
                self.reference_acceleration_saturated,

            'reference_acceleration_saturated_joints':
                self.reference_acceleration_saturated_joints,

            'reference_max_abs_velocity_rad_s':
                self.reference_max_abs_velocity_rad_s,

            'reference_max_abs_acceleration_rad_s2':
                self.reference_max_abs_acceleration_rad_s2,


            'reference_generator_valid':
                self.reference_generator_valid,

            'reference_generator_error':
                self.reference_generator_error,

            'reference_generator_joint_count':
                self.reference_generator_joint_count,

            'reference_generator_position_count':
                len(
                    self.generated_reference_positions
                ),

            'reference_generator_velocity_count':
                len(
                    self.generated_reference_velocities
                ),

            'reference_generator_acceleration_count':
                len(
                    self.generated_reference_accelerations
                ),


            'candidate_message_valid':
                self.candidate_message_valid,

            'candidate_message_error':
                self.candidate_message_error,

            'candidate_message_joint_count':
                self.candidate_message_joint_count,

            'candidate_message_point_count':
                self.candidate_message_point_count,

            'candidate_message_position_count':
                self.candidate_message_position_count,

            'candidate_message_velocity_count':
                self.candidate_message_velocity_count,

            'candidate_message_acceleration_count':
                self.candidate_message_acceleration_count,

            'candidate_message_effort_count':
                self.candidate_message_effort_count,

            'candidate_message_time_from_start_sec':
                self.candidate_message_time_from_start_sec,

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

            'contact_valid':
                bool(contact_valid),

            'contact_error':
                self.contact_error,

            'support_mode':
                self.support_mode,

            'left_contact':
                self.left_contact,

            'right_contact':
                self.right_contact,

            'left_contact_confidence':
                self.left_contact_confidence,

            'right_contact_confidence':
                self.right_contact_confidence,

            'contact_estimate_valid':
                self.contact_estimate_valid,

            'contact_synchronized_inputs':
                self.contact_synchronized_inputs,

            'pelvis_stationary':
                self.pelvis_stationary,

            'contact_status_message':
                self.contact_status_message,

            'contact_used_for_command_authorization':
                False,

            'max_abs_correction_rad':
                self.final_max_abs_correction_rad,

            'candidate_is_command':
                False,

            'direct_jtc_output':
                False,


            'balance_diagnostic_level':
                self.balance_diagnostic_level,

            'balance_diagnostic_reason':
                self.balance_diagnostic_reason,

            'balance_diagnostic_ok':
                self.balance_diagnostic_ok,

            'balance_diagnostic_warning_count':
                self.balance_diagnostic_warning_count,

            'balance_diagnostic_error_count':
                self.balance_diagnostic_error_count,

            'balance_diagnostic_warnings':
                self.balance_diagnostic_warnings,

            'balance_diagnostic_errors':
                self.balance_diagnostic_errors,

            'software_authorization_policy':
                'JOINT_LIMIT_ONLY',

            'diagnostics_affect_command_authorization':
                False,


            'command_source_arbitration_enabled':
                bool(
                    self.get_parameter(
                        'command_source_arbitration_enabled'
                    ).value
                ),

            'command_source_name':
                str(
                    self.get_parameter(
                        'command_source_name'
                    ).value
                ),

            'command_source_priority':
                int(
                    self.get_parameter(
                        'command_source_priority'
                    ).value
                ),

            'command_source_available':
                self.command_source_available,

            'command_source_eligible':
                self.command_source_eligible,

            'command_source_selected':
                self.command_source_selected,

            'command_source_reason':
                self.command_source_reason,

            'arbitration_affects_safety_authorization':
                False,


            'source_transfer_pending':
                self.source_transfer_pending,

            'source_transfer_initialized':
                self.source_transfer_initialized,

            'source_transfer_count':
                self.source_transfer_count,

            'source_transfer_reason':
                self.source_transfer_reason,

            'source_transfer_max_position_jump_rad':
                self.source_transfer_max_position_jump_rad,

            'source_transfer_bumpless_policy':
                'RESEED_FROM_Q_ACTUAL',

            'source_transfer_affects_safety_authorization':
                False,


            'joint_limit_interlock_enabled':
                bool(
                    self.get_parameter(
                        'joint_limit_interlock_enabled'
                    ).value
                ),

            'joint_limit_status_received':
                self.joint_limit_status_received,

            'joint_limit_status_valid':
                self.joint_limit_status_valid,

            'joint_limit_status_name':
                self.joint_limit_status_name,

            'joint_limit_status_reason':
                self.joint_limit_status_reason,

            'joint_limit_status_age_sec':
                self.joint_limit_status_age_sec,

            'joint_limit_status_timeout_sec':
                float(
                    self.get_parameter(
                        'joint_limit_status_timeout_sec'
                    ).value
                ),

            'joint_limit_interlock_authorized':
                self.joint_limit_interlock_authorized,

            'joint_limit_interlock_reason':
                self.joint_limit_interlock_reason,

            'joint_limit_interlock_policy':
                'JOINT_LIMIT_ONLY',

            'joint_limit_interlock_is_final_authority':
                False,


            'static_qualification_ready_previous':
                self.static_qualification_ready_previous,

            'static_qualification_active':
                self.static_qualification_active,

            'static_qualification_complete':
                self.static_qualification_complete,

            'static_qualification_pass':
                self.static_qualification_pass,

            'static_qualification_reason':
                self.static_qualification_reason,

            'static_qualification_elapsed_sec':
                self.static_qualification_elapsed_sec,

            'static_qualification_duration_sec':
                float(
                    self.get_parameter(
                        'static_qualification_duration_sec'
                    ).value
                ),

            'static_qualification_max_abs_roll_error_rad':
                self.static_qualification_max_abs_roll_error_rad,

            'static_qualification_max_abs_pitch_error_rad':
                self.static_qualification_max_abs_pitch_error_rad,

            'static_qualification_max_combined_correction_rad':
                self.static_qualification_max_combined_correction_rad,

            'static_qualification_max_joint_correction_rad':
                self.static_qualification_max_joint_correction_rad,

            'static_qualification_max_reference_velocity_rad_s':
                self.static_qualification_max_reference_velocity_rad_s,

            'static_qualification_max_reference_acceleration_rad_s2':
                self.static_qualification_max_reference_acceleration_rad_s2,


            'positive_roll_test_active':
                self.positive_roll_test_active,

            'positive_roll_test_complete':
                self.positive_roll_test_complete,

            'positive_roll_test_pass':
                self.positive_roll_test_pass,

            'positive_roll_test_reason':
                self.positive_roll_test_reason,

            'positive_roll_test_elapsed_sec':
                self.positive_roll_test_elapsed_sec,

            'positive_roll_test_peak_error_rad':
                self.positive_roll_test_peak_error_rad,

            'positive_roll_test_peak_control_rad':
                self.positive_roll_test_peak_control_rad,

            'positive_roll_test_disturbance_detected':
                self.positive_roll_test_disturbance_detected,

            'positive_roll_test_initial_error_sign_ok':
                self.positive_roll_test_initial_error_sign_ok,

            'positive_roll_test_control_sign_ok':
                self.positive_roll_test_control_sign_ok,

            'positive_roll_test_recovered':
                self.positive_roll_test_recovered,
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

        contact_age = self.input_age(
            self.last_contact_time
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

        contact_timeout = float(
            self.get_parameter(
                'contact_timeout_sec'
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

        contact_valid = (
            contact_age is not None
            and contact_age <= contact_timeout
            and self.contact_error == 'OK'
            and self.contact_valid
        )

        self.try_initialize_nominal_reference(
            joint_valid,
            imu_valid,
            contact_valid,
        )

        self.update_balance_state_machine(
            joint_valid,
            imu_valid,
            contact_valid,
        )

        self.update_roll_error_estimate()
        self.update_pitch_error_estimate()

        self.update_roll_pd_controller()
        self.update_pitch_pd_controller()

        self.update_combined_balance_controller()
        self.update_ankle_roll_strategy()
        self.update_ankle_pitch_strategy()
        self.update_hip_roll_strategy()
        self.update_hip_pitch_strategy()
        self.update_knee_compensation_strategy()

        self.update_joint_correction_allocation()
        self.update_final_position_correction_limits()
        self.update_reference_rate_limiter()
        self.update_23_joint_reference_generator()

        if (
            self.initialized
            and joint_valid
            and imu_valid
            and contact_valid
            and self.balance_state in (
                BALANCE_STATE_HOLD,
                BALANCE_STATE_ACTIVE,
            )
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

        self.update_joint_limit_interlock()
        self.update_command_source_arbitration_status()
        self.update_bumpless_source_transfer()

        self.update_balance_diagnostics(
            joint_valid,
            imu_valid,
            contact_valid,
        )

        start_positive_roll_test = bool(
            self.get_parameter(
                'start_positive_roll_test'
            ).value
        )

        positive_roll_start_rising_edge = bool(
            start_positive_roll_test
            and not self.previous_start_positive_roll_test
        )

        if positive_roll_start_rising_edge:

            self.positive_roll_test_active = True
            self.positive_roll_test_complete = False
            self.positive_roll_test_pass = False

            self.positive_roll_test_start_time_sec = (
                self.get_clock().now().nanoseconds
                * 1.0e-9
            )

            self.positive_roll_test_elapsed_sec = 0.0
            self.positive_roll_test_reason = 'ARMED'

            self.positive_roll_test_peak_error_rad = 0.0
            self.positive_roll_test_peak_control_rad = 0.0

            self.positive_roll_test_disturbance_detected = False
            self.positive_roll_test_initial_error_sign_ok = False
            self.positive_roll_test_control_sign_ok = False
            self.positive_roll_test_recovered = False

        self.previous_start_positive_roll_test = (
            start_positive_roll_test
        )

        self.update_static_standing_qualification()
        self.update_positive_roll_test()

        self.publish_status(
            joint_valid,
            imu_valid,
            contact_valid,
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
