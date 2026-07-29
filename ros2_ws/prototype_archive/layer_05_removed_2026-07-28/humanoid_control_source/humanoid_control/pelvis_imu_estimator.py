#!/usr/bin/env python3

"""
Pelvis IMU estimator for ASIMOV v1 standing and balance control.

Inputs
------
/humanoid/state/synchronized
    humanoid_control_msgs/msg/HumanoidState

Outputs
-------
/humanoid/state/pelvis_imu
    humanoid_control_msgs/msg/PelvisImuState

/diagnostics
    diagnostic_msgs/msg/DiagnosticArray

Services
--------
/pelvis_imu_estimator/recalibrate
    std_srvs/srv/Trigger

Important design constraints
----------------------------
1. This node does not consume foot force/torque data.
2. All IMU axes are transformed using a configured quaternion.
3. No undocumented sign swaps are used.
4. Gyroscope bias is calibrated only while the robot is stationary.
5. Accelerometer correction is disabled during strong linear acceleration.
6. Yaw is diagnostic until an external heading reference is available.
7. This is not the hard real-time joint-effort loop.
"""

import math
from typing import List, Optional, Sequence, Tuple

import rclpy
from rclpy.executors import ExternalShutdownException
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from humanoid_control_msgs.msg import HumanoidState, PelvisImuState
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from std_srvs.srv import Trigger


# Fixed ASIMOV v1 canonical joint order.
#
# The synchronized HumanoidState message is expected to use exactly this
# order. The aggregator already maps incoming JointState data by name.
CANONICAL_JOINTS = [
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
    'left_shoulder_pitch_joint',
    'left_shoulder_roll_joint',
    'left_shoulder_yaw_joint',
    'left_elbow_joint',
    'left_wrist_yaw_joint',
    'right_shoulder_pitch_joint',
    'right_shoulder_roll_joint',
    'right_shoulder_yaw_joint',
    'right_elbow_joint',
    'right_wrist_yaw_joint',
    'waist_yaw_joint',
    'neck_yaw_joint',
    'neck_pitch_joint',
]


# Local state constants are kept equal to PelvisImuState constants.
CALIBRATION_WAITING_FOR_VALID_STATE = 0
CALIBRATION_WAITING_FOR_STATIONARY = 1
CALIBRATION_COLLECTING_BIAS = 2
CALIBRATION_READY = 3
CALIBRATION_FAULT = 4


def finite_sequence(values: Sequence[float]) -> bool:
    """Return True only when every numeric element is finite."""

    return all(math.isfinite(float(value)) for value in values)


def vector_norm(vector: Sequence[float]) -> float:
    """Calculate a three-dimensional Euclidean vector norm."""

    return math.sqrt(
        float(vector[0]) * float(vector[0])
        + float(vector[1]) * float(vector[1])
        + float(vector[2]) * float(vector[2])
    )


def normalize_quaternion(
    quaternion: Sequence[float],
) -> Optional[Tuple[float, float, float, float]]:
    """
    Normalize an x, y, z, w quaternion.

    None is returned when the quaternion is non-finite or has nearly
    zero magnitude.
    """

    if len(quaternion) != 4 or not finite_sequence(quaternion):
        return None

    x, y, z, w = [float(value) for value in quaternion]

    norm = math.sqrt(x * x + y * y + z * z + w * w)

    if norm < 1.0e-12:
        return None

    return x / norm, y / norm, z / norm, w / norm


def quaternion_conjugate(
    quaternion: Sequence[float],
) -> Tuple[float, float, float, float]:
    """Return the conjugate of a normalized x, y, z, w quaternion."""

    x, y, z, w = quaternion
    return -x, -y, -z, w


def quaternion_multiply(
    left: Sequence[float],
    right: Sequence[float],
) -> Tuple[float, float, float, float]:
    """
    Hamilton product of two x, y, z, w quaternions.

    The returned quaternion represents left multiplied by right.
    """

    x1, y1, z1, w1 = left
    x2, y2, z2, w2 = right

    return (
        w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
        w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
        w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
        w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
    )


def rotate_vector(
    quaternion: Sequence[float],
    vector: Sequence[float],
) -> Tuple[float, float, float]:
    """
    Rotate a 3-D vector with an x, y, z, w quaternion.

    quaternion must describe the rotation from the source frame into
    the destination frame.
    """

    vector_quaternion = (
        float(vector[0]),
        float(vector[1]),
        float(vector[2]),
        0.0,
    )

    rotated = quaternion_multiply(
        quaternion_multiply(quaternion, vector_quaternion),
        quaternion_conjugate(quaternion),
    )

    return rotated[0], rotated[1], rotated[2]


def quaternion_to_rpy(
    quaternion: Sequence[float],
) -> Tuple[float, float, float]:
    """Convert a normalized x, y, z, w quaternion to roll, pitch, yaw."""

    x, y, z, w = quaternion

    sin_roll_cos_pitch = 2.0 * (w * x + y * z)
    cos_roll_cos_pitch = 1.0 - 2.0 * (x * x + y * y)
    roll = math.atan2(sin_roll_cos_pitch, cos_roll_cos_pitch)

    sin_pitch = 2.0 * (w * y - z * x)

    if abs(sin_pitch) >= 1.0:
        pitch = math.copysign(math.pi / 2.0, sin_pitch)
    else:
        pitch = math.asin(sin_pitch)

    sin_yaw_cos_pitch = 2.0 * (w * z + x * y)
    cos_yaw_cos_pitch = 1.0 - 2.0 * (y * y + z * z)
    yaw = math.atan2(sin_yaw_cos_pitch, cos_yaw_cos_pitch)

    return roll, pitch, yaw


def rpy_to_quaternion(
    roll: float,
    pitch: float,
    yaw: float,
) -> Tuple[float, float, float, float]:
    """Convert roll, pitch, yaw into a normalized x, y, z, w quaternion."""

    half_roll = 0.5 * roll
    half_pitch = 0.5 * pitch
    half_yaw = 0.5 * yaw

    cr = math.cos(half_roll)
    sr = math.sin(half_roll)
    cp = math.cos(half_pitch)
    sp = math.sin(half_pitch)
    cy = math.cos(half_yaw)
    sy = math.sin(half_yaw)

    quaternion = (
        sr * cp * cy - cr * sp * sy,
        cr * sp * cy + sr * cp * sy,
        cr * cp * sy - sr * sp * cy,
        cr * cp * cy + sr * sp * sy,
    )

    normalized = normalize_quaternion(quaternion)

    if normalized is None:
        return 0.0, 0.0, 0.0, 1.0

    return normalized


def wrap_angle(angle: float) -> float:
    """Wrap an angle to the range [-pi, pi]."""

    return math.atan2(math.sin(angle), math.cos(angle))


def stamp_to_nanoseconds(stamp) -> int:
    """Convert a builtin_interfaces/Time-like value to nanoseconds."""

    return int(stamp.sec) * 1_000_000_000 + int(stamp.nanosec)


def set_time_message(destination, source) -> None:
    """Copy sec and nanosec fields between ROS time messages."""

    destination.sec = int(source.sec)
    destination.nanosec = int(source.nanosec)


class PelvisImuEstimator(Node):
    """Calibrated pelvis attitude estimator for standing and balance."""

    def __init__(self) -> None:
        super().__init__('pelvis_imu_estimator')

        # ------------------------------------------------------------------
        # Topic and frame parameters
        # ------------------------------------------------------------------
        self.declare_parameter(
            'input_topic',
            '/humanoid/state/synchronized',
        )
        self.declare_parameter(
            'output_topic',
            '/humanoid/state/pelvis_imu',
        )
        self.declare_parameter(
            'output_frame_id',
            'pelvis_link',
        )

        # ------------------------------------------------------------------
        # Timing and publication parameters
        # ------------------------------------------------------------------
        self.declare_parameter('nominal_rate_hz', 200.0)
        self.declare_parameter('diagnostic_rate_hz', 10.0)
        self.declare_parameter('max_source_age_sec', 0.150)
        self.declare_parameter('future_tolerance_sec', 0.010)
        self.declare_parameter('min_dt_sec', 0.0005)
        self.declare_parameter('max_dt_sec', 0.0500)

        # Distinguish a genuine reset_world time jump from a small
        # out-of-order callback.
        self.declare_parameter(
            'time_reset_threshold_sec',
            0.500,
        )

        # ------------------------------------------------------------------
        # Stationary-detection parameters
        # ------------------------------------------------------------------
        self.declare_parameter('gravity_mps2', 9.80665)
        self.declare_parameter('stationary_max_joint_speed', 0.020)
        self.declare_parameter('stationary_max_gyro_norm', 0.030)
        self.declare_parameter('stationary_accel_tolerance', 0.350)
        self.declare_parameter('stationary_required_samples', 50)

        # ------------------------------------------------------------------
        # Bias-calibration parameters
        # ------------------------------------------------------------------
        self.declare_parameter('bias_sample_count', 400)
        self.declare_parameter('bias_max_stddev', 0.010)

        # ------------------------------------------------------------------
        # Filter parameters
        # ------------------------------------------------------------------
        self.declare_parameter('complementary_tau_sec', 0.500)
        self.declare_parameter('gyro_lpf_tau_sec', 0.020)
        self.declare_parameter('accel_correction_tolerance', 1.200)

        # ------------------------------------------------------------------
        # Fixed IMU mounting transformation.
        #
        # The quaternion rotates vectors from pelvis_imu_link coordinates
        # into pelvis_link coordinates:
        #
        #     vector_pelvis = R_P_I * vector_imu
        #
        # Quaternion order is x, y, z, w.
        # ------------------------------------------------------------------
        self.declare_parameter(
            'imu_to_pelvis_quaternion',
            [0.0, 0.0, 0.0, 1.0],
        )

        # Some drivers report stationary specific force as +g upward,
        # while incorrectly configured systems may use the opposite sign.
        #
        # Keep this at +1.0 for the initial MuJoCo test. Change it only
        # after checking the actual stationary acceleration direction.
        self.declare_parameter('accel_gravity_sign', 1.0)

        self.input_topic = str(
            self.get_parameter('input_topic').value
        )
        self.output_topic = str(
            self.get_parameter('output_topic').value
        )
        self.output_frame_id = str(
            self.get_parameter('output_frame_id').value
        )

        self.nominal_rate_hz = float(
            self.get_parameter('nominal_rate_hz').value
        )
        self.diagnostic_rate_hz = float(
            self.get_parameter('diagnostic_rate_hz').value
        )
        self.max_source_age_sec = float(
            self.get_parameter('max_source_age_sec').value
        )
        self.future_tolerance_sec = float(
            self.get_parameter('future_tolerance_sec').value
        )
        self.min_dt_sec = float(
            self.get_parameter('min_dt_sec').value
        )
        self.max_dt_sec = float(
            self.get_parameter('max_dt_sec').value
        )

        self.time_reset_threshold_sec = float(
            self.get_parameter(
                'time_reset_threshold_sec'
            ).value
        )

        self.gravity_mps2 = float(
            self.get_parameter('gravity_mps2').value
        )
        self.stationary_max_joint_speed = float(
            self.get_parameter('stationary_max_joint_speed').value
        )
        self.stationary_max_gyro_norm = float(
            self.get_parameter('stationary_max_gyro_norm').value
        )
        self.stationary_accel_tolerance = float(
            self.get_parameter('stationary_accel_tolerance').value
        )
        self.stationary_required_samples = int(
            self.get_parameter('stationary_required_samples').value
        )

        self.bias_sample_count = int(
            self.get_parameter('bias_sample_count').value
        )
        self.bias_max_stddev = float(
            self.get_parameter('bias_max_stddev').value
        )

        self.complementary_tau_sec = float(
            self.get_parameter('complementary_tau_sec').value
        )
        self.gyro_lpf_tau_sec = float(
            self.get_parameter('gyro_lpf_tau_sec').value
        )
        self.accel_correction_tolerance = float(
            self.get_parameter('accel_correction_tolerance').value
        )

        configured_mounting_quaternion = list(
            self.get_parameter('imu_to_pelvis_quaternion').value
        )
        self.accel_gravity_sign = float(
            self.get_parameter('accel_gravity_sign').value
        )

        # ------------------------------------------------------------------
        # Validate configuration without terminating the shell or launch.
        #
        # A configuration fault keeps the node alive so that /diagnostics
        # can explain the problem.
        # ------------------------------------------------------------------
        configuration_errors: List[str] = []

        if not self.input_topic:
            configuration_errors.append('input_topic is empty')

        if not self.output_topic:
            configuration_errors.append('output_topic is empty')

        if not self.output_frame_id:
            configuration_errors.append('output_frame_id is empty')

        if self.nominal_rate_hz <= 0.0:
            configuration_errors.append('nominal_rate_hz must be positive')

        if self.diagnostic_rate_hz <= 0.0:
            configuration_errors.append(
                'diagnostic_rate_hz must be positive'
            )

        if self.gravity_mps2 <= 0.0:
            configuration_errors.append('gravity_mps2 must be positive')

        if self.min_dt_sec <= 0.0:
            configuration_errors.append('min_dt_sec must be positive')

        if self.max_dt_sec <= self.min_dt_sec:
            configuration_errors.append(
                'max_dt_sec must be greater than min_dt_sec'
            )

        if (
            self.time_reset_threshold_sec
            <= self.max_dt_sec
        ):
            configuration_errors.append(
                'time_reset_threshold_sec must be greater '
                'than max_dt_sec'
            )

        if self.stationary_required_samples <= 0:
            configuration_errors.append(
                'stationary_required_samples must be positive'
            )

        if self.bias_sample_count <= 1:
            configuration_errors.append(
                'bias_sample_count must be greater than one'
            )

        if self.complementary_tau_sec <= 0.0:
            configuration_errors.append(
                'complementary_tau_sec must be positive'
            )

        if self.gyro_lpf_tau_sec < 0.0:
            configuration_errors.append(
                'gyro_lpf_tau_sec cannot be negative'
            )

        if abs(abs(self.accel_gravity_sign) - 1.0) > 1.0e-9:
            configuration_errors.append(
                'accel_gravity_sign must be +1.0 or -1.0'
            )

        normalized_mounting_quaternion = normalize_quaternion(
            configured_mounting_quaternion
        )

        if normalized_mounting_quaternion is None:
            configuration_errors.append(
                'imu_to_pelvis_quaternion is invalid'
            )
            self.q_p_i = (0.0, 0.0, 0.0, 1.0)
        else:
            self.q_p_i = normalized_mounting_quaternion

        self.configuration_valid = not configuration_errors

        if self.configuration_valid:
            self.configuration_fault_text = ''
        else:
            self.configuration_fault_text = '; '.join(
                configuration_errors
            )

        # ------------------------------------------------------------------
        # ROS interfaces
        # ------------------------------------------------------------------
        state_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        diagnostic_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.state_subscription = self.create_subscription(
            HumanoidState,
            self.input_topic,
            self.state_callback,
            state_qos,
        )

        self.state_publisher = self.create_publisher(
            PelvisImuState,
            self.output_topic,
            state_qos,
        )

        self.diagnostic_publisher = self.create_publisher(
            DiagnosticArray,
            '/diagnostics',
            diagnostic_qos,
        )

        self.recalibration_service = self.create_service(
            Trigger,
            '~/recalibrate',
            self.recalibrate_callback,
        )

        self.diagnostic_timer = self.create_timer(
            1.0 / max(self.diagnostic_rate_hz, 1.0e-6),
            self.publish_diagnostics,
        )

        # ------------------------------------------------------------------
        # Estimator state
        # ------------------------------------------------------------------
        self.sequence = 0
        self.calibration_state = (
            CALIBRATION_WAITING_FOR_VALID_STATE
            if self.configuration_valid
            else CALIBRATION_FAULT
        )

        self.status_message = (
            'Waiting for a valid synchronized state'
            if self.configuration_valid
            else f'Configuration fault: {self.configuration_fault_text}'
        )

        self.bias_valid = False
        self.gyro_bias = [0.0, 0.0, 0.0]
        self.bias_samples: List[Tuple[float, float, float]] = []
        self.bias_stddev = [0.0, 0.0, 0.0]

        self.stationary = False
        self.stationary_sample_count = 0

        self.last_source_nanoseconds: Optional[int] = None
        self.last_source_age_sec = math.nan
        self.last_dt_sec = 0.0

        self.suppressed_duplicate_count = 0
        self.suppressed_out_of_order_count = 0
        self.time_epoch_reset_count = 0
        self.large_forward_gap_count = 0

        self.filter_initialized = False
        self.roll = 0.0
        self.pitch = 0.0
        self.yaw = 0.0

        self.roll_rate = 0.0
        self.pitch_rate = 0.0
        self.yaw_rate = 0.0

        self.filtered_gyro = [0.0, 0.0, 0.0]
        self.accelerometer_correction_used = False
        self.estimate_valid = False

        self.last_acceleration_norm = math.nan
        self.last_max_joint_speed = math.nan
        self.last_stationary_gyro_norm = math.nan

        self.last_orientation = (0.0, 0.0, 0.0, 1.0)
        self.last_angular_velocity = (0.0, 0.0, 0.0)
        self.last_linear_acceleration = (0.0, 0.0, 0.0)

        self.get_logger().info(
            'Started pelvis IMU estimator: '
            'HumanoidState input, stationary gyro-bias calibration, '
            'pelvis-frame transform, and no F/T feedback.'
        )

        if not self.configuration_valid:
            self.get_logger().error(self.status_message)

    def validate_input(
        self,
        message: HumanoidState,
    ) -> Tuple[
        bool,
        str,
        object,
        int,
        float,
        Tuple[float, float, float, float],
        Tuple[float, float, float],
        Tuple[float, float, float],
        float,
    ]:
        """
        Validate one synchronized state.

        Returns:
            valid,
            reason,
            source stamp object,
            source timestamp in nanoseconds,
            source age,
            normalized raw orientation,
            raw angular velocity,
            raw acceleration,
            maximum absolute joint speed.
        """

        fallback_stamp = message.header.stamp

        if not message.synchronized:
            return (
                False,
                'HumanoidState synchronized flag is false',
                fallback_stamp,
                0,
                math.nan,
                (0.0, 0.0, 0.0, 1.0),
                (0.0, 0.0, 0.0),
                (0.0, 0.0, 0.0),
                math.nan,
            )

        if not message.joint_state_valid:
            return (
                False,
                'HumanoidState joint_state_valid flag is false',
                fallback_stamp,
                0,
                math.nan,
                (0.0, 0.0, 0.0, 1.0),
                (0.0, 0.0, 0.0),
                (0.0, 0.0, 0.0),
                math.nan,
            )

        if not message.imu_valid:
            return (
                False,
                'HumanoidState imu_valid flag is false',
                fallback_stamp,
                0,
                math.nan,
                (0.0, 0.0, 0.0, 1.0),
                (0.0, 0.0, 0.0),
                (0.0, 0.0, 0.0),
                math.nan,
            )

        if list(message.joint_names) != CANONICAL_JOINTS:
            return (
                False,
                'HumanoidState joint order is not canonical ASIMOV v1 order',
                fallback_stamp,
                0,
                math.nan,
                (0.0, 0.0, 0.0, 1.0),
                (0.0, 0.0, 0.0),
                (0.0, 0.0, 0.0),
                math.nan,
            )

        if len(message.position) != len(CANONICAL_JOINTS):
            return (
                False,
                'HumanoidState position array does not contain 25 joints',
                fallback_stamp,
                0,
                math.nan,
                (0.0, 0.0, 0.0, 1.0),
                (0.0, 0.0, 0.0),
                (0.0, 0.0, 0.0),
                math.nan,
            )

        if len(message.velocity) != len(CANONICAL_JOINTS):
            return (
                False,
                'HumanoidState velocity array does not contain 25 joints',
                fallback_stamp,
                0,
                math.nan,
                (0.0, 0.0, 0.0, 1.0),
                (0.0, 0.0, 0.0),
                (0.0, 0.0, 0.0),
                math.nan,
            )

        if not finite_sequence(message.position):
            return (
                False,
                'HumanoidState contains a non-finite joint position',
                fallback_stamp,
                0,
                math.nan,
                (0.0, 0.0, 0.0, 1.0),
                (0.0, 0.0, 0.0),
                (0.0, 0.0, 0.0),
                math.nan,
            )

        if not finite_sequence(message.velocity):
            return (
                False,
                'HumanoidState contains a non-finite joint velocity',
                fallback_stamp,
                0,
                math.nan,
                (0.0, 0.0, 0.0, 1.0),
                (0.0, 0.0, 0.0),
                (0.0, 0.0, 0.0),
                math.nan,
            )

        raw_orientation = normalize_quaternion(
            (
                message.pelvis_orientation.x,
                message.pelvis_orientation.y,
                message.pelvis_orientation.z,
                message.pelvis_orientation.w,
            )
        )

        if raw_orientation is None:
            return (
                False,
                'Pelvis orientation quaternion is invalid',
                fallback_stamp,
                0,
                math.nan,
                (0.0, 0.0, 0.0, 1.0),
                (0.0, 0.0, 0.0),
                (0.0, 0.0, 0.0),
                math.nan,
            )

        raw_angular_velocity = (
            float(message.pelvis_angular_velocity.x),
            float(message.pelvis_angular_velocity.y),
            float(message.pelvis_angular_velocity.z),
        )

        raw_acceleration = (
            float(message.pelvis_linear_acceleration.x),
            float(message.pelvis_linear_acceleration.y),
            float(message.pelvis_linear_acceleration.z),
        )

        if not finite_sequence(raw_angular_velocity):
            return (
                False,
                'Pelvis angular velocity contains a non-finite value',
                fallback_stamp,
                0,
                math.nan,
                raw_orientation,
                (0.0, 0.0, 0.0),
                raw_acceleration,
                math.nan,
            )

        if not finite_sequence(raw_acceleration):
            return (
                False,
                'Pelvis linear acceleration contains a non-finite value',
                fallback_stamp,
                0,
                math.nan,
                raw_orientation,
                raw_angular_velocity,
                (0.0, 0.0, 0.0),
                math.nan,
            )

        imu_stamp_nanoseconds = stamp_to_nanoseconds(message.imu_stamp)

        if imu_stamp_nanoseconds > 0:
            source_stamp = message.imu_stamp
            source_nanoseconds = imu_stamp_nanoseconds
        else:
            source_stamp = message.header.stamp
            source_nanoseconds = stamp_to_nanoseconds(
                message.header.stamp
            )

        if source_nanoseconds <= 0:
            return (
                False,
                'Source timestamp is zero or invalid',
                source_stamp,
                source_nanoseconds,
                math.nan,
                raw_orientation,
                raw_angular_velocity,
                raw_acceleration,
                math.nan,
            )

        current_nanoseconds = self.get_clock().now().nanoseconds

        if current_nanoseconds > 0:
            source_age_sec = (
                current_nanoseconds - source_nanoseconds
            ) * 1.0e-9
        else:
            source_age_sec = 0.0

        if source_age_sec > self.max_source_age_sec:
            return (
                False,
                (
                    'Source state is stale: '
                    f'{source_age_sec:.6f} s'
                ),
                source_stamp,
                source_nanoseconds,
                source_age_sec,
                raw_orientation,
                raw_angular_velocity,
                raw_acceleration,
                math.nan,
            )

        if source_age_sec < -self.future_tolerance_sec:
            return (
                False,
                (
                    'Source timestamp is excessively in the future: '
                    f'{source_age_sec:.6f} s'
                ),
                source_stamp,
                source_nanoseconds,
                source_age_sec,
                raw_orientation,
                raw_angular_velocity,
                raw_acceleration,
                math.nan,
            )

        maximum_joint_speed = max(
            abs(float(value)) for value in message.velocity
        )

        return (
            True,
            'Valid synchronized state',
            source_stamp,
            source_nanoseconds,
            source_age_sec,
            raw_orientation,
            raw_angular_velocity,
            raw_acceleration,
            maximum_joint_speed,
        )

    def initialize_filter(
        self,
        pelvis_orientation: Sequence[float],
    ) -> None:
        """Initialize filtered roll, pitch, and yaw from orientation."""

        self.roll, self.pitch, self.yaw = quaternion_to_rpy(
            pelvis_orientation
        )

        self.filtered_gyro = [0.0, 0.0, 0.0]
        self.roll_rate = 0.0
        self.pitch_rate = 0.0
        self.yaw_rate = 0.0

        self.accelerometer_correction_used = False
        self.filter_initialized = True

    def calculate_bias_statistics(
        self,
    ) -> Tuple[List[float], List[float]]:
        """Calculate per-axis mean and sample standard deviation."""

        sample_count = len(self.bias_samples)

        means = [
            sum(sample[axis] for sample in self.bias_samples)
            / float(sample_count)
            for axis in range(3)
        ]

        if sample_count <= 1:
            return means, [math.inf, math.inf, math.inf]

        standard_deviations: List[float] = []

        for axis in range(3):
            variance = (
                sum(
                    (
                        sample[axis] - means[axis]
                    ) * (
                        sample[axis] - means[axis]
                    )
                    for sample in self.bias_samples
                )
                / float(sample_count - 1)
            )

            standard_deviations.append(math.sqrt(max(variance, 0.0)))

        return means, standard_deviations

    def body_rates_to_euler_rates(
        self,
        body_rates: Sequence[float],
    ) -> Optional[Tuple[float, float, float]]:
        """
        Convert pelvis body angular rates p, q, r into Euler rates.

        The estimator rejects orientations too close to the Euler pitch
        singularity. Normal standing operation is far from this region.
        """

        p_rate, q_rate, r_rate = body_rates

        sin_roll = math.sin(self.roll)
        cos_roll = math.cos(self.roll)
        cos_pitch = math.cos(self.pitch)

        if abs(cos_pitch) < 0.10:
            return None

        tan_pitch = math.tan(self.pitch)

        roll_rate = (
            p_rate
            + sin_roll * tan_pitch * q_rate
            + cos_roll * tan_pitch * r_rate
        )

        pitch_rate = (
            cos_roll * q_rate
            - sin_roll * r_rate
        )

        yaw_rate = (
            sin_roll / cos_pitch * q_rate
            + cos_roll / cos_pitch * r_rate
        )

        return roll_rate, pitch_rate, yaw_rate

    def update_filter(
        self,
        pelvis_angular_velocity: Sequence[float],
        pelvis_acceleration: Sequence[float],
        dt_sec: float,
    ) -> bool:
        """
        Update bias-corrected gyro, Euler prediction, and gravity correction.

        True is returned when the filter update is numerically valid.
        """

        corrected_gyro = [
            float(pelvis_angular_velocity[axis])
            - float(self.gyro_bias[axis])
            for axis in range(3)
        ]

        if self.gyro_lpf_tau_sec <= 0.0:
            gyro_coefficient = 0.0
        else:
            gyro_coefficient = (
                self.gyro_lpf_tau_sec
                / (self.gyro_lpf_tau_sec + dt_sec)
            )

        for axis in range(3):
            self.filtered_gyro[axis] = (
                gyro_coefficient * self.filtered_gyro[axis]
                + (1.0 - gyro_coefficient) * corrected_gyro[axis]
            )

        euler_rates = self.body_rates_to_euler_rates(
            self.filtered_gyro
        )

        if euler_rates is None:
            self.status_message = (
                'Pitch is too close to the Euler-rate singularity'
            )
            return False

        self.roll_rate = euler_rates[0]
        self.pitch_rate = euler_rates[1]
        self.yaw_rate = euler_rates[2]

        predicted_roll = wrap_angle(
            self.roll + self.roll_rate * dt_sec
        )

        predicted_pitch = wrap_angle(
            self.pitch + self.pitch_rate * dt_sec
        )

        predicted_yaw = wrap_angle(
            self.yaw + self.yaw_rate * dt_sec
        )

        acceleration_norm = vector_norm(pelvis_acceleration)

        acceleration_for_tilt = (
            self.accel_gravity_sign
            * float(pelvis_acceleration[0]),
            self.accel_gravity_sign
            * float(pelvis_acceleration[1]),
            self.accel_gravity_sign
            * float(pelvis_acceleration[2]),
        )

        self.accelerometer_correction_used = (
            abs(acceleration_norm - self.gravity_mps2)
            <= self.accel_correction_tolerance
        )

        if self.accelerometer_correction_used:
            acceleration_roll = math.atan2(
                acceleration_for_tilt[1],
                acceleration_for_tilt[2],
            )

            acceleration_pitch = math.atan2(
                -acceleration_for_tilt[0],
                math.sqrt(
                    acceleration_for_tilt[1]
                    * acceleration_for_tilt[1]
                    + acceleration_for_tilt[2]
                    * acceleration_for_tilt[2]
                ),
            )

            complementary_coefficient = (
                self.complementary_tau_sec
                / (self.complementary_tau_sec + dt_sec)
            )

            roll_error = wrap_angle(
                acceleration_roll - predicted_roll
            )

            pitch_error = wrap_angle(
                acceleration_pitch - predicted_pitch
            )

            self.roll = wrap_angle(
                predicted_roll
                + (1.0 - complementary_coefficient) * roll_error
            )

            self.pitch = wrap_angle(
                predicted_pitch
                + (1.0 - complementary_coefficient) * pitch_error
            )
        else:
            self.roll = predicted_roll
            self.pitch = predicted_pitch

        self.yaw = predicted_yaw

        return finite_sequence(
            [
                self.roll,
                self.pitch,
                self.yaw,
                self.roll_rate,
                self.pitch_rate,
                self.yaw_rate,
                *self.filtered_gyro,
            ]
        )

    def publish_state(
        self,
        source_stamp,
        source_age_sec: float,
        dt_sec: float,
        orientation: Sequence[float],
        angular_velocity: Sequence[float],
        linear_acceleration: Sequence[float],
        acceleration_norm: float,
        estimate_valid: bool,
    ) -> None:
        """Publish one PelvisImuState message."""

        output = PelvisImuState()

        output.header.stamp = self.get_clock().now().to_msg()
        output.header.frame_id = self.output_frame_id

        output.sequence = self.sequence
        self.sequence += 1

        set_time_message(output.source_stamp, source_stamp)

        output.source_age_sec = float(source_age_sec)
        output.dt_sec = float(dt_sec)

        output.orientation.x = float(orientation[0])
        output.orientation.y = float(orientation[1])
        output.orientation.z = float(orientation[2])
        output.orientation.w = float(orientation[3])

        output.angular_velocity.x = float(angular_velocity[0])
        output.angular_velocity.y = float(angular_velocity[1])
        output.angular_velocity.z = float(angular_velocity[2])

        output.linear_acceleration.x = float(linear_acceleration[0])
        output.linear_acceleration.y = float(linear_acceleration[1])
        output.linear_acceleration.z = float(linear_acceleration[2])

        output.gyro_bias.x = float(self.gyro_bias[0])
        output.gyro_bias.y = float(self.gyro_bias[1])
        output.gyro_bias.z = float(self.gyro_bias[2])

        output.roll = float(self.roll)
        output.pitch = float(self.pitch)
        output.yaw = float(self.yaw)

        output.roll_rate = float(self.roll_rate)
        output.pitch_rate = float(self.pitch_rate)
        output.yaw_rate = float(self.yaw_rate)

        output.acceleration_norm = float(acceleration_norm)

        output.stationary = bool(self.stationary)
        output.bias_valid = bool(self.bias_valid)
        output.accelerometer_correction_used = bool(
            self.accelerometer_correction_used
        )
        output.estimate_valid = bool(estimate_valid)

        output.calibration_state = int(self.calibration_state)
        output.status_message = str(self.status_message)

        self.state_publisher.publish(output)

    def publish_invalid_state(
        self,
        source_stamp,
        source_age_sec: float,
        reason: str,
    ) -> None:
        """
        Publish an explicit invalid state.

        This allows downstream safety logic to react immediately instead
        of continuing to use a previously valid message.
        """

        self.stationary = False
        self.accelerometer_correction_used = False
        self.estimate_valid = False
        self.status_message = reason

        self.publish_state(
            source_stamp=source_stamp,
            source_age_sec=source_age_sec,
            dt_sec=0.0,
            orientation=self.last_orientation,
            angular_velocity=(0.0, 0.0, 0.0),
            linear_acceleration=self.last_linear_acceleration,
            acceleration_norm=(
                self.last_acceleration_norm
                if math.isfinite(self.last_acceleration_norm)
                else 0.0
            ),
            estimate_valid=False,
        )

    def state_callback(
        self,
        message: HumanoidState,
    ) -> None:
        """Process one synchronized robot-state message."""

        try:
            if not self.configuration_valid:
                self.calibration_state = CALIBRATION_FAULT
                self.publish_invalid_state(
                    source_stamp=message.header.stamp,
                    source_age_sec=math.nan,
                    reason=(
                        'Configuration fault: '
                        f'{self.configuration_fault_text}'
                    ),
                )
                return

            (
                input_valid,
                input_reason,
                source_stamp,
                source_nanoseconds,
                source_age_sec,
                raw_orientation,
                raw_angular_velocity,
                raw_acceleration,
                maximum_joint_speed,
            ) = self.validate_input(message)

            if not input_valid:
                self.last_source_nanoseconds = None
                self.filter_initialized = False
                self.estimate_valid = False

                if self.bias_valid:
                    self.calibration_state = (
                        CALIBRATION_WAITING_FOR_VALID_STATE
                    )
                else:
                    self.calibration_state = (
                        CALIBRATION_WAITING_FOR_VALID_STATE
                    )

                self.publish_invalid_state(
                    source_stamp=source_stamp,
                    source_age_sec=source_age_sec,
                    reason=input_reason,
                )
                return

            # --------------------------------------------------------------
            # Transform raw IMU vectors from the IMU frame into pelvis_link.
            # --------------------------------------------------------------
            pelvis_angular_velocity = rotate_vector(
                self.q_p_i,
                raw_angular_velocity,
            )

            pelvis_acceleration = rotate_vector(
                self.q_p_i,
                raw_acceleration,
            )

            # q_W_P = q_W_I multiplied by inverse(q_P_I)
            pelvis_orientation = quaternion_multiply(
                raw_orientation,
                quaternion_conjugate(self.q_p_i),
            )

            normalized_pelvis_orientation = normalize_quaternion(
                pelvis_orientation
            )

            if normalized_pelvis_orientation is None:
                self.calibration_state = CALIBRATION_FAULT
                self.status_message = (
                    'Transformed pelvis orientation is invalid'
                )
                self.publish_invalid_state(
                    source_stamp=source_stamp,
                    source_age_sec=source_age_sec,
                    reason=self.status_message,
                )
                return

            pelvis_orientation = normalized_pelvis_orientation

            acceleration_norm = vector_norm(pelvis_acceleration)

            self.last_orientation = pelvis_orientation
            self.last_angular_velocity = pelvis_angular_velocity
            self.last_linear_acceleration = pelvis_acceleration
            self.last_acceleration_norm = acceleration_norm
            self.last_source_age_sec = source_age_sec
            self.last_max_joint_speed = maximum_joint_speed

            # --------------------------------------------------------------
            # Validate source-time progression.
            #
            # Duplicate and small out-of-order samples are discarded without
            # changing calibration, bias, filter, or downstream validity.
            #
            # A large backward jump is a new reset_world epoch. The accepted
            # gyro bias is retained, while integration history is rebuilt
            # from the fresh absolute IMU quaternion.
            # --------------------------------------------------------------
            if self.last_source_nanoseconds is None:
                dt_sec = 0.0
            else:
                dt_sec = (
                    source_nanoseconds
                    - self.last_source_nanoseconds
                ) * 1.0e-9

                if dt_sec <= 0.0:
                    if (
                        dt_sec
                        < -self.time_reset_threshold_sec
                    ):
                        self.time_epoch_reset_count += 1

                        self.last_source_nanoseconds = (
                            source_nanoseconds
                        )

                        self.last_dt_sec = 0.0
                        self.stationary = False
                        self.filter_initialized = False
                        self.accelerometer_correction_used = False

                        if self.bias_valid:
                            self.calibration_state = (
                                CALIBRATION_READY
                            )

                            self.initialize_filter(
                                pelvis_orientation
                            )

                            self.estimate_valid = True
                            self.status_message = (
                                'Simulation-time epoch reset detected; '
                                'retained gyro bias and reinitialized '
                                'the attitude filter'
                            )
                        else:
                            self.bias_samples = []
                            self.stationary_sample_count = 0
                            self.estimate_valid = False
                            self.calibration_state = (
                                CALIBRATION_WAITING_FOR_VALID_STATE
                            )

                            self.status_message = (
                                'Simulation-time epoch reset detected; '
                                'waiting to restart calibration'
                            )

                        # Do not publish the discontinuity sample. The next
                        # strictly newer sample starts the new epoch.
                        return

                    if dt_sec == 0.0:
                        self.suppressed_duplicate_count += 1
                    else:
                        self.suppressed_out_of_order_count += 1

                    return

                if dt_sec < self.min_dt_sec:
                    self.suppressed_duplicate_count += 1
                    return

                if dt_sec > self.max_dt_sec:
                    self.large_forward_gap_count += 1

                    self.last_source_nanoseconds = (
                        source_nanoseconds
                    )

                    self.last_dt_sec = 0.0
                    self.stationary = False
                    self.filter_initialized = False
                    self.accelerometer_correction_used = False

                    if self.bias_valid:
                        self.calibration_state = (
                            CALIBRATION_READY
                        )

                        self.initialize_filter(
                            pelvis_orientation
                        )

                        self.estimate_valid = True
                        self.status_message = (
                            'Large source-time gap detected; '
                            'retained gyro bias and reinitialized '
                            'the attitude filter'
                        )
                    else:
                        self.bias_samples = []
                        self.stationary_sample_count = 0
                        self.estimate_valid = False
                        self.calibration_state = (
                            CALIBRATION_WAITING_FOR_VALID_STATE
                        )

                        self.status_message = (
                            'Large source-time gap detected; '
                            'waiting to restart calibration'
                        )

                    # The first sample after a long gap establishes a new
                    # integration origin and is not published.
                    return

            self.last_source_nanoseconds = source_nanoseconds
            self.last_dt_sec = dt_sec

            # --------------------------------------------------------------
            # Stationary detection.
            #
            # Before calibration, raw angular velocity is used.
            # After calibration, the estimated bias is removed first.
            # --------------------------------------------------------------
            stationary_angular_velocity = [
                pelvis_angular_velocity[axis]
                - (
                    self.gyro_bias[axis]
                    if self.bias_valid
                    else 0.0
                )
                for axis in range(3)
            ]

            stationary_gyro_norm = vector_norm(
                stationary_angular_velocity
            )

            self.last_stationary_gyro_norm = stationary_gyro_norm

            joint_motion_ok = (
                maximum_joint_speed
                <= self.stationary_max_joint_speed
            )

            gyro_motion_ok = (
                stationary_gyro_norm
                <= self.stationary_max_gyro_norm
            )

            acceleration_ok = (
                abs(acceleration_norm - self.gravity_mps2)
                <= self.stationary_accel_tolerance
            )

            self.stationary = (
                joint_motion_ok
                and gyro_motion_ok
                and acceleration_ok
            )

            # --------------------------------------------------------------
            # Recover from a transient invalid-input state.
            # --------------------------------------------------------------
            if (
                self.calibration_state
                == CALIBRATION_WAITING_FOR_VALID_STATE
            ):
                if self.bias_valid:
                    self.calibration_state = CALIBRATION_READY
                    self.initialize_filter(pelvis_orientation)
                    self.status_message = (
                        'Valid input restored; retained gyro bias '
                        'and reinitialized the filter'
                    )
                else:
                    self.calibration_state = (
                        CALIBRATION_WAITING_FOR_STATIONARY
                    )
                    self.status_message = (
                        'Waiting for stationary robot'
                    )

            # --------------------------------------------------------------
            # Wait for stable consecutive stationary samples.
            # --------------------------------------------------------------
            if (
                self.calibration_state
                == CALIBRATION_WAITING_FOR_STATIONARY
            ):
                if self.stationary:
                    self.stationary_sample_count += 1

                    self.status_message = (
                        'Confirming stationary state: '
                        f'{self.stationary_sample_count}/'
                        f'{self.stationary_required_samples}'
                    )

                    if (
                        self.stationary_sample_count
                        >= self.stationary_required_samples
                    ):
                        self.calibration_state = (
                            CALIBRATION_COLLECTING_BIAS
                        )
                        self.bias_samples = []
                        self.stationary_sample_count = 0
                        self.status_message = (
                            'Stationary state accepted; '
                            'collecting gyro bias'
                        )
                else:
                    self.stationary_sample_count = 0
                    self.status_message = (
                        'Waiting for stationary robot'
                    )

            # --------------------------------------------------------------
            # Collect and validate gyro-bias samples.
            # --------------------------------------------------------------
            if (
                self.calibration_state
                == CALIBRATION_COLLECTING_BIAS
            ):
                if not self.stationary:
                    self.calibration_state = (
                        CALIBRATION_WAITING_FOR_STATIONARY
                    )
                    self.bias_samples = []
                    self.stationary_sample_count = 0
                    self.status_message = (
                        'Robot moved during bias collection; '
                        'waiting for stationary robot'
                    )
                else:
                    self.bias_samples.append(
                        (
                            float(pelvis_angular_velocity[0]),
                            float(pelvis_angular_velocity[1]),
                            float(pelvis_angular_velocity[2]),
                        )
                    )

                    self.status_message = (
                        'Collecting gyro bias: '
                        f'{len(self.bias_samples)}/'
                        f'{self.bias_sample_count}'
                    )

                    if len(self.bias_samples) >= self.bias_sample_count:
                        means, standard_deviations = (
                            self.calculate_bias_statistics()
                        )

                        self.bias_stddev = standard_deviations

                        if (
                            max(standard_deviations)
                            <= self.bias_max_stddev
                        ):
                            self.gyro_bias = means
                            self.bias_valid = True
                            self.calibration_state = (
                                CALIBRATION_READY
                            )

                            self.initialize_filter(
                                pelvis_orientation
                            )

                            self.status_message = (
                                'Gyro bias calibration accepted'
                            )
                        else:
                            self.bias_valid = False
                            self.gyro_bias = [0.0, 0.0, 0.0]
                            self.bias_samples = []
                            self.stationary_sample_count = 0
                            self.calibration_state = (
                                CALIBRATION_WAITING_FOR_STATIONARY
                            )

                            self.status_message = (
                                'Gyro bias rejected because '
                                'sample variation was too high'
                            )

            # --------------------------------------------------------------
            # Update the attitude filter after calibration.
            # --------------------------------------------------------------
            if self.calibration_state == CALIBRATION_READY:
                if not self.filter_initialized:
                    self.initialize_filter(
                        pelvis_orientation
                    )

                    # Absolute quaternion initialization is valid even
                    # though no integration interval exists yet.
                    filter_valid = True

                elif dt_sec >= self.min_dt_sec:
                    filter_valid = self.update_filter(
                        pelvis_angular_velocity,
                        pelvis_acceleration,
                        dt_sec,
                    )

                else:
                    filter_valid = True

                self.estimate_valid = (
                    self.bias_valid
                    and self.filter_initialized
                    and filter_valid
                    and finite_sequence(
                        [
                            self.roll,
                            self.pitch,
                            self.yaw,
                            self.roll_rate,
                            self.pitch_rate,
                            self.yaw_rate,
                        ]
                    )
                )

                if self.estimate_valid:
                    self.status_message = (
                        'Pelvis IMU estimate valid'
                    )
            else:
                self.estimate_valid = False
                self.accelerometer_correction_used = False

                raw_roll, raw_pitch, raw_yaw = quaternion_to_rpy(
                    pelvis_orientation
                )

                self.roll = raw_roll
                self.pitch = raw_pitch
                self.yaw = raw_yaw

                self.roll_rate = 0.0
                self.pitch_rate = 0.0
                self.yaw_rate = 0.0

            if (
                self.calibration_state == CALIBRATION_READY
                and self.filter_initialized
            ):
                output_orientation = rpy_to_quaternion(
                    self.roll,
                    self.pitch,
                    self.yaw,
                )

                output_angular_velocity = tuple(
                    self.filtered_gyro
                )
            else:
                output_orientation = pelvis_orientation

                output_angular_velocity = tuple(
                    pelvis_angular_velocity[axis]
                    - (
                        self.gyro_bias[axis]
                        if self.bias_valid
                        else 0.0
                    )
                    for axis in range(3)
                )

            self.publish_state(
                source_stamp=source_stamp,
                source_age_sec=source_age_sec,
                dt_sec=dt_sec,
                orientation=output_orientation,
                angular_velocity=output_angular_velocity,
                linear_acceleration=pelvis_acceleration,
                acceleration_norm=acceleration_norm,
                estimate_valid=self.estimate_valid,
            )

        except Exception as exception:
            self.calibration_state = CALIBRATION_FAULT
            self.estimate_valid = False
            self.filter_initialized = False

            self.status_message = (
                'Unhandled estimator exception: '
                f'{type(exception).__name__}: {exception}'
            )

            self.get_logger().error(self.status_message)

            self.publish_invalid_state(
                source_stamp=message.header.stamp,
                source_age_sec=math.nan,
                reason=self.status_message,
            )

    def recalibrate_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """Clear bias and restart the complete calibration sequence."""

        del request

        self.bias_valid = False
        self.gyro_bias = [0.0, 0.0, 0.0]
        self.bias_stddev = [0.0, 0.0, 0.0]
        self.bias_samples = []

        self.stationary = False
        self.stationary_sample_count = 0

        self.last_source_nanoseconds = None
        self.filter_initialized = False

        self.roll = 0.0
        self.pitch = 0.0
        self.yaw = 0.0

        self.roll_rate = 0.0
        self.pitch_rate = 0.0
        self.yaw_rate = 0.0

        self.filtered_gyro = [0.0, 0.0, 0.0]
        self.accelerometer_correction_used = False
        self.estimate_valid = False

        self.calibration_state = (
            CALIBRATION_WAITING_FOR_VALID_STATE
            if self.configuration_valid
            else CALIBRATION_FAULT
        )

        self.status_message = (
            'Manual recalibration requested; '
            'waiting for valid synchronized input'
            if self.configuration_valid
            else f'Configuration fault: {self.configuration_fault_text}'
        )

        response.success = self.configuration_valid
        response.message = self.status_message

        return response

    def publish_diagnostics(self) -> None:
        """Publish estimator status and key calibration variables."""

        diagnostic_array = DiagnosticArray()
        diagnostic_array.header.stamp = self.get_clock().now().to_msg()

        status = DiagnosticStatus()
        status.name = 'pelvis_imu_estimator'
        status.hardware_id = 'pelvis_imu'

        if self.calibration_state == CALIBRATION_FAULT:
            status.level = DiagnosticStatus.ERROR
        elif self.estimate_valid:
            status.level = DiagnosticStatus.OK
        else:
            status.level = DiagnosticStatus.WARN

        status.message = self.status_message

        values = {
            'calibration_state': self.calibration_state,
            'status_message': self.status_message,
            'stationary': self.stationary,
            'stationary_sample_count': self.stationary_sample_count,
            'bias_samples_collected': len(self.bias_samples),
            'bias_samples_required': self.bias_sample_count,
            'bias_valid': self.bias_valid,
            'estimate_valid': self.estimate_valid,
            'accelerometer_correction_used': (
                self.accelerometer_correction_used
            ),
            'source_age_sec': self.last_source_age_sec,
            'dt_sec': self.last_dt_sec,
            'suppressed_duplicate_count': (
                self.suppressed_duplicate_count
            ),
            'suppressed_out_of_order_count': (
                self.suppressed_out_of_order_count
            ),
            'time_epoch_reset_count': (
                self.time_epoch_reset_count
            ),
            'large_forward_gap_count': (
                self.large_forward_gap_count
            ),
            'maximum_joint_speed': self.last_max_joint_speed,
            'stationary_gyro_norm': (
                self.last_stationary_gyro_norm
            ),
            'acceleration_norm': self.last_acceleration_norm,
            'gyro_bias_x': self.gyro_bias[0],
            'gyro_bias_y': self.gyro_bias[1],
            'gyro_bias_z': self.gyro_bias[2],
            'gyro_bias_stddev_x': self.bias_stddev[0],
            'gyro_bias_stddev_y': self.bias_stddev[1],
            'gyro_bias_stddev_z': self.bias_stddev[2],
            'roll': self.roll,
            'pitch': self.pitch,
            'yaw_diagnostic': self.yaw,
            'roll_rate': self.roll_rate,
            'pitch_rate': self.pitch_rate,
            'yaw_rate': self.yaw_rate,
            'input_topic': self.input_topic,
            'output_topic': self.output_topic,
            'output_frame_id': self.output_frame_id,
            'foot_ft_dependency': 'none',
        }

        status.values = [
            KeyValue(key=str(key), value=str(value))
            for key, value in values.items()
        ]

        diagnostic_array.status.append(status)
        self.diagnostic_publisher.publish(diagnostic_array)


def main(args=None) -> None:
    """
    Run the pelvis IMU estimator and handle ROS shutdown races cleanly.

    The exact rclpy take-message conversion RuntimeError is ignored only
    after the ROS context has already entered shutdown. During normal
    operation the same exception is re-raised.
    """

    rclpy.init(args=args)

    node = PelvisImuEstimator()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        # Normal terminal or ros2 launch SIGINT shutdown.
        pass

    except ExternalShutdownException:
        # The executor observed that its ROS context was shut down.
        pass

    except RuntimeError as exception:
        shutdown_take_message_error = bool(
            not rclpy.ok()
            and (
                "Unable to convert call argument to Python object"
                in str(exception)
            )
        )

        if not shutdown_take_message_error:
            raise

    finally:
        try:
            node.destroy_node()

        except KeyboardInterrupt:
            # A second SIGINT may arrive while node entities are destroyed.
            pass

        except RuntimeError:
            # Suppress cleanup-time handle errors only after ROS shutdown.
            if rclpy.ok():
                raise

        finally:
            if rclpy.ok():
                rclpy.shutdown()


if __name__ == '__main__':
    main()
