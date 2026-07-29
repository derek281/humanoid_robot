#!/usr/bin/env python3

"""
Control-safe foot-contact estimator for ASIMOV v1.

Mandatory inputs
----------------
/humanoid/state/synchronized
    humanoid_control_msgs/msg/HumanoidState

/humanoid/state/pelvis_imu
    humanoid_control_msgs/msg/PelvisImuState

Outputs
-------
/humanoid/state/contact
    humanoid_control_msgs/msg/ContactState

/diagnostics
    diagnostic_msgs/msg/DiagnosticArray

Service
-------
~/reset
    std_srvs/srv/Trigger

Design constraints
------------------
1. No mandatory foot force/torque subscription.
2. No force-z or center-of-pressure dependency.
3. Ambiguous contact evidence produces SUPPORT_UNKNOWN.
4. A support-mode transition requires consecutive confirming samples.
5. While a transition is pending, the published mode is UNKNOWN.
6. Flight is not inferred from leg velocity alone.
"""

import math
from typing import Dict, List, Optional, Sequence, Tuple

import rclpy
from rclpy.executors import ExternalShutdownException
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from humanoid_control_msgs.msg import (
    ContactState,
    HumanoidState,
    PelvisImuState,
)
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from std_srvs.srv import Trigger


LEFT_LEG_JOINTS = [
    'left_hip_pitch_joint',
    'left_hip_roll_joint',
    'left_hip_yaw_joint',
    'left_knee_joint',
    'left_ankle_pitch_joint',
    'left_ankle_roll_joint',
]

RIGHT_LEG_JOINTS = [
    'right_hip_pitch_joint',
    'right_hip_roll_joint',
    'right_hip_yaw_joint',
    'right_knee_joint',
    'right_ankle_pitch_joint',
    'right_ankle_roll_joint',
]


def finite_sequence(values: Sequence[float]) -> bool:
    """Return True only when all values are finite."""

    return all(math.isfinite(float(value)) for value in values)


def clamp(value: float, minimum: float, maximum: float) -> float:
    """Clamp a numeric value to a closed interval."""

    return max(minimum, min(maximum, value))


def stamp_to_nanoseconds(stamp) -> int:
    """Convert a builtin_interfaces/Time-like message to nanoseconds."""

    return int(stamp.sec) * 1_000_000_000 + int(stamp.nanosec)


def copy_stamp(destination, source) -> None:
    """Copy sec and nanosec between ROS time messages."""

    destination.sec = int(source.sec)
    destination.nanosec = int(source.nanosec)


class ContactStateEstimator(Node):
    """Conservative kinematic foot-contact estimator."""

    def __init__(self) -> None:
        super().__init__('contact_state_estimator')

        # ------------------------------------------------------------------
        # Topic parameters
        # ------------------------------------------------------------------
        self.declare_parameter(
            'humanoid_state_topic',
            '/humanoid/state/synchronized',
        )
        self.declare_parameter(
            'pelvis_imu_topic',
            '/humanoid/state/pelvis_imu',
        )
        self.declare_parameter(
            'output_topic',
            '/humanoid/state/contact',
        )
        self.declare_parameter(
            'output_frame_id',
            'pelvis_link',
        )

        # ------------------------------------------------------------------
        # Timing and synchronization limits
        # ------------------------------------------------------------------
        self.declare_parameter('max_input_skew_sec', 0.020)
        self.declare_parameter('max_source_age_sec', 0.150)
        self.declare_parameter('future_tolerance_sec', 0.010)
        self.declare_parameter('diagnostic_rate_hz', 10.0)

        # ------------------------------------------------------------------
        # Kinematic classification parameters
        # ------------------------------------------------------------------
        self.declare_parameter(
            'support_max_leg_speed_rad_s',
            0.030,
        )
        self.declare_parameter(
            'swing_min_leg_speed_rad_s',
            0.100,
        )
        self.declare_parameter(
            'maximum_support_tilt_rad',
            0.600,
        )
        self.declare_parameter(
            'required_candidate_samples',
            10,
        )
        self.declare_parameter(
            'allow_kinematic_single_support',
            True,
        )

        self.humanoid_state_topic = str(
            self.get_parameter('humanoid_state_topic').value
        )
        self.pelvis_imu_topic = str(
            self.get_parameter('pelvis_imu_topic').value
        )
        self.output_topic = str(
            self.get_parameter('output_topic').value
        )
        self.output_frame_id = str(
            self.get_parameter('output_frame_id').value
        )

        self.max_input_skew_sec = float(
            self.get_parameter('max_input_skew_sec').value
        )
        self.max_source_age_sec = float(
            self.get_parameter('max_source_age_sec').value
        )
        self.future_tolerance_sec = float(
            self.get_parameter('future_tolerance_sec').value
        )
        self.diagnostic_rate_hz = float(
            self.get_parameter('diagnostic_rate_hz').value
        )

        self.support_max_leg_speed = float(
            self.get_parameter(
                'support_max_leg_speed_rad_s'
            ).value
        )
        self.swing_min_leg_speed = float(
            self.get_parameter(
                'swing_min_leg_speed_rad_s'
            ).value
        )
        self.maximum_support_tilt = float(
            self.get_parameter('maximum_support_tilt_rad').value
        )
        self.required_candidate_samples = int(
            self.get_parameter('required_candidate_samples').value
        )
        self.allow_kinematic_single_support = bool(
            self.get_parameter(
                'allow_kinematic_single_support'
            ).value
        )

        # ------------------------------------------------------------------
        # Configuration validation
        # ------------------------------------------------------------------
        configuration_errors: List[str] = []

        if not self.humanoid_state_topic:
            configuration_errors.append(
                'humanoid_state_topic is empty'
            )

        if not self.pelvis_imu_topic:
            configuration_errors.append(
                'pelvis_imu_topic is empty'
            )

        if not self.output_topic:
            configuration_errors.append('output_topic is empty')

        if self.max_input_skew_sec < 0.0:
            configuration_errors.append(
                'max_input_skew_sec cannot be negative'
            )

        if self.max_source_age_sec <= 0.0:
            configuration_errors.append(
                'max_source_age_sec must be positive'
            )

        if self.support_max_leg_speed <= 0.0:
            configuration_errors.append(
                'support_max_leg_speed_rad_s must be positive'
            )

        if (
            self.swing_min_leg_speed
            <= self.support_max_leg_speed
        ):
            configuration_errors.append(
                'swing_min_leg_speed_rad_s must be greater than '
                'support_max_leg_speed_rad_s'
            )

        if self.maximum_support_tilt <= 0.0:
            configuration_errors.append(
                'maximum_support_tilt_rad must be positive'
            )

        if self.required_candidate_samples <= 0:
            configuration_errors.append(
                'required_candidate_samples must be positive'
            )

        if self.diagnostic_rate_hz <= 0.0:
            configuration_errors.append(
                'diagnostic_rate_hz must be positive'
            )

        self.configuration_valid = not configuration_errors
        self.configuration_fault = '; '.join(configuration_errors)

        # ------------------------------------------------------------------
        # ROS interfaces
        # ------------------------------------------------------------------
        state_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        diagnostic_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.humanoid_subscription = self.create_subscription(
            HumanoidState,
            self.humanoid_state_topic,
            self.humanoid_state_callback,
            state_qos,
        )

        self.pelvis_subscription = self.create_subscription(
            PelvisImuState,
            self.pelvis_imu_topic,
            self.pelvis_imu_callback,
            state_qos,
        )

        self.contact_publisher = self.create_publisher(
            ContactState,
            self.output_topic,
            state_qos,
        )

        self.diagnostic_publisher = self.create_publisher(
            DiagnosticArray,
            '/diagnostics',
            diagnostic_qos,
        )

        self.reset_service = self.create_service(
            Trigger,
            '~/reset',
            self.reset_callback,
        )

        self.diagnostic_timer = self.create_timer(
            1.0 / max(self.diagnostic_rate_hz, 1.0e-6),
            self.publish_diagnostics,
        )

        # ------------------------------------------------------------------
        # Runtime state
        # ------------------------------------------------------------------
        self.latest_humanoid_state: Optional[HumanoidState] = None

        self.sequence = 0

        self.committed_mode = ContactState.SUPPORT_UNKNOWN
        self.candidate_mode = ContactState.SUPPORT_UNKNOWN
        self.candidate_count = 0

        self.mode_enter_source_nanoseconds: Optional[int] = None

        self.last_source_age_sec = math.nan
        self.last_input_skew_sec = math.nan

        self.last_left_leg_speed = math.nan
        self.last_right_leg_speed = math.nan

        self.last_roll = math.nan
        self.last_pitch = math.nan
        self.last_pelvis_stationary = False

        self.last_synchronized_inputs = False
        self.last_estimate_valid = False

        self.last_evidence_mode = ContactState.EVIDENCE_NONE
        self.last_status_message = (
            'Waiting for synchronized HumanoidState and PelvisImuState'
            if self.configuration_valid
            else f'Configuration fault: {self.configuration_fault}'
        )

        if self.configuration_valid:
            self.get_logger().info(
                'Started contact-state estimator: synchronized joint '
                'and pelvis IMU input, conservative kinematic contact, '
                'and no F/T feedback.'
            )
        else:
            self.get_logger().error(self.last_status_message)

    def reset_runtime_state(self) -> None:
        """Reset mode history without altering ROS configuration."""

        self.latest_humanoid_state = None

        self.committed_mode = ContactState.SUPPORT_UNKNOWN
        self.candidate_mode = ContactState.SUPPORT_UNKNOWN
        self.candidate_count = 0

        self.mode_enter_source_nanoseconds = None

        self.last_synchronized_inputs = False
        self.last_estimate_valid = False
        self.last_evidence_mode = ContactState.EVIDENCE_NONE

        self.last_status_message = (
            'Waiting for synchronized HumanoidState and PelvisImuState'
        )

    def reset_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """Reset support-state history and candidate persistence."""

        del request

        self.reset_runtime_state()

        response.success = self.configuration_valid

        if self.configuration_valid:
            response.message = (
                'Contact-state estimator reset; waiting for valid inputs'
            )
        else:
            response.message = (
                f'Configuration fault: {self.configuration_fault}'
            )

        return response

    def humanoid_state_callback(
        self,
        message: HumanoidState,
    ) -> None:
        """Store the latest synchronized joint-state snapshot."""

        self.latest_humanoid_state = message

    def humanoid_source_stamp(
        self,
        message: HumanoidState,
    ):
        """
        Select the source timestamp corresponding to the pelvis IMU data.

        The aggregator normally provides imu_stamp. The header timestamp is
        used only as a fallback.
        """

        if stamp_to_nanoseconds(message.imu_stamp) > 0:
            return message.imu_stamp

        return message.header.stamp

    def validate_humanoid_state(
        self,
        message: HumanoidState,
    ) -> Tuple[bool, str, Dict[str, float]]:
        """Validate joint names, arrays, flags, and required leg joints."""

        if not message.synchronized:
            return False, 'HumanoidState synchronized flag is false', {}

        if not message.joint_state_valid:
            return False, 'HumanoidState joint state is invalid', {}

        if not message.imu_valid:
            return False, 'HumanoidState IMU state is invalid', {}

        if len(message.joint_names) != len(message.velocity):
            return (
                False,
                'Joint-name and velocity arrays have different lengths',
                {},
            )

        if not finite_sequence(message.velocity):
            return False, 'Joint velocity contains a non-finite value', {}

        velocity_by_name = {
            str(name): float(velocity)
            for name, velocity in zip(
                message.joint_names,
                message.velocity,
            )
        }

        required_joints = LEFT_LEG_JOINTS + RIGHT_LEG_JOINTS

        missing_joints = [
            joint_name
            for joint_name in required_joints
            if joint_name not in velocity_by_name
        ]

        if missing_joints:
            return (
                False,
                'Missing required leg joints: '
                + ', '.join(missing_joints),
                {},
            )

        return True, 'HumanoidState valid', velocity_by_name

    def validate_pelvis_state(
        self,
        message: PelvisImuState,
    ) -> Tuple[bool, str]:
        """Validate the completed Section 05-06.08 estimator output."""

        if (
            message.calibration_state
            != PelvisImuState.CALIBRATION_READY
        ):
            return False, 'Pelvis IMU calibration is not READY'

        if not message.bias_valid:
            return False, 'Pelvis IMU gyro bias is invalid'

        if not message.estimate_valid:
            return False, 'Pelvis IMU estimate is invalid'

        values = [
            message.roll,
            message.pitch,
            message.roll_rate,
            message.pitch_rate,
            message.yaw_rate,
            message.source_age_sec,
        ]

        if not finite_sequence(values):
            return False, 'Pelvis IMU state contains a non-finite value'

        return True, 'PelvisImuState valid'

    def leg_speed(
        self,
        velocity_by_name: Dict[str, float],
        joint_names: Sequence[str],
    ) -> float:
        """Return the maximum absolute joint speed for one leg."""

        return max(
            abs(float(velocity_by_name[joint_name]))
            for joint_name in joint_names
        )

    def quiet_confidence(self, speed: float) -> float:
        """
        Calculate confidence that a leg is sufficiently motionless.

        A zero-speed leg receives confidence 1.0. Confidence reaches zero
        at support_max_leg_speed.
        """

        return clamp(
            1.0 - speed / self.support_max_leg_speed,
            0.0,
            1.0,
        )

    def swing_confidence(self, speed: float) -> float:
        """
        Calculate confidence that a leg is intentionally moving.

        Confidence increases between support and swing thresholds.
        """

        denominator = (
            self.swing_min_leg_speed
            - self.support_max_leg_speed
        )

        return clamp(
            (
                speed - self.support_max_leg_speed
            ) / denominator,
            0.0,
            1.0,
        )

    def tilt_confidence(
        self,
        roll: float,
        pitch: float,
    ) -> float:
        """Reduce support confidence as pelvis tilt approaches the limit."""

        maximum_tilt = max(abs(roll), abs(pitch))

        return clamp(
            1.0 - maximum_tilt / self.maximum_support_tilt,
            0.0,
            1.0,
        )

    def classify_candidate(
        self,
        left_leg_speed: float,
        right_leg_speed: float,
        pelvis_message: PelvisImuState,
    ) -> Tuple[int, int, float, float, str]:
        """
        Classify one conservative support-mode candidate.

        Returns:
            candidate mode,
            evidence mode,
            left contact confidence,
            right contact confidence,
            status text.
        """

        roll = float(pelvis_message.roll)
        pitch = float(pelvis_message.pitch)

        maximum_tilt = max(abs(roll), abs(pitch))

        if maximum_tilt > self.maximum_support_tilt:
            return (
                ContactState.SUPPORT_UNKNOWN,
                ContactState.EVIDENCE_NONE,
                0.0,
                0.0,
                (
                    'Pelvis tilt exceeds support-classification limit: '
                    f'{maximum_tilt:.6f} rad'
                ),
            )

        left_quiet = (
            left_leg_speed <= self.support_max_leg_speed
        )
        right_quiet = (
            right_leg_speed <= self.support_max_leg_speed
        )

        left_swing = (
            left_leg_speed >= self.swing_min_leg_speed
        )
        right_swing = (
            right_leg_speed >= self.swing_min_leg_speed
        )

        tilt_confidence = self.tilt_confidence(
            roll,
            pitch,
        )

        if (
            pelvis_message.stationary
            and left_quiet
            and right_quiet
        ):
            confidence = min(
                self.quiet_confidence(left_leg_speed),
                self.quiet_confidence(right_leg_speed),
                tilt_confidence,
            )

            return (
                ContactState.SUPPORT_DOUBLE,
                ContactState.EVIDENCE_STATIONARY_DOUBLE_SUPPORT,
                confidence,
                confidence,
                'Stationary pelvis and both legs quiet',
            )

        if self.allow_kinematic_single_support:
            if left_quiet and right_swing:
                left_confidence = min(
                    self.quiet_confidence(left_leg_speed),
                    self.swing_confidence(right_leg_speed),
                    tilt_confidence,
                )

                return (
                    ContactState.SUPPORT_LEFT,
                    ContactState.EVIDENCE_KINEMATIC_SINGLE_SUPPORT,
                    left_confidence,
                    0.0,
                    'Left leg quiet and right leg moving',
                )

            if right_quiet and left_swing:
                right_confidence = min(
                    self.quiet_confidence(right_leg_speed),
                    self.swing_confidence(left_leg_speed),
                    tilt_confidence,
                )

                return (
                    ContactState.SUPPORT_RIGHT,
                    ContactState.EVIDENCE_KINEMATIC_SINGLE_SUPPORT,
                    0.0,
                    right_confidence,
                    'Right leg quiet and left leg moving',
                )

        return (
            ContactState.SUPPORT_UNKNOWN,
            ContactState.EVIDENCE_NONE,
            0.0,
            0.0,
            'Contact evidence is ambiguous',
        )

    def apply_persistence(
        self,
        candidate_mode: int,
        source_nanoseconds: int,
    ) -> Tuple[int, bool, str]:
        """
        Apply conservative transition persistence.

        A changed candidate causes an immediate UNKNOWN output until the
        new candidate remains stable for required_candidate_samples.
        """

        if candidate_mode == ContactState.SUPPORT_UNKNOWN:
            self.candidate_mode = ContactState.SUPPORT_UNKNOWN
            self.candidate_count = 0
            self.committed_mode = ContactState.SUPPORT_UNKNOWN
            self.mode_enter_source_nanoseconds = source_nanoseconds

            return (
                ContactState.SUPPORT_UNKNOWN,
                False,
                'Support mode is unknown',
            )

        if candidate_mode == self.committed_mode:
            self.candidate_mode = candidate_mode
            self.candidate_count = self.required_candidate_samples

            return (
                self.committed_mode,
                True,
                'Committed support mode remains valid',
            )

        if candidate_mode != self.candidate_mode:
            self.candidate_mode = candidate_mode
            self.candidate_count = 1
        else:
            self.candidate_count += 1

        if self.candidate_count < self.required_candidate_samples:
            return (
                ContactState.SUPPORT_UNKNOWN,
                False,
                (
                    'Support transition pending: '
                    f'{self.candidate_count}/'
                    f'{self.required_candidate_samples}'
                ),
            )

        self.committed_mode = candidate_mode
        self.mode_enter_source_nanoseconds = source_nanoseconds

        return (
            self.committed_mode,
            True,
            'Support-mode transition accepted',
        )

    def publish_contact_state(
        self,
        pelvis_message: PelvisImuState,
        source_stamp,
        source_nanoseconds: int,
        source_age_sec: float,
        output_mode: int,
        evidence_mode: int,
        left_confidence: float,
        right_confidence: float,
        left_leg_speed: float,
        right_leg_speed: float,
        synchronized_inputs: bool,
        estimate_valid: bool,
        status_message: str,
    ) -> None:
        """Publish one ContactState message."""

        output = ContactState()

        output.header.stamp = self.get_clock().now().to_msg()
        output.header.frame_id = self.output_frame_id

        output.sequence = self.sequence
        self.sequence += 1

        copy_stamp(output.source_stamp, source_stamp)

        output.source_age_sec = float(source_age_sec)

        if (
            self.mode_enter_source_nanoseconds is not None
            and source_nanoseconds
            >= self.mode_enter_source_nanoseconds
        ):
            output.support_state_age_sec = (
                source_nanoseconds
                - self.mode_enter_source_nanoseconds
            ) * 1.0e-9
        else:
            output.support_state_age_sec = 0.0

        output.support_mode = int(output_mode)

        output.left_contact = output_mode in (
            ContactState.SUPPORT_LEFT,
            ContactState.SUPPORT_DOUBLE,
        )

        output.right_contact = output_mode in (
            ContactState.SUPPORT_RIGHT,
            ContactState.SUPPORT_DOUBLE,
        )

        if output.left_contact:
            output.left_contact_confidence = float(left_confidence)
        else:
            output.left_contact_confidence = 0.0

        if output.right_contact:
            output.right_contact_confidence = float(right_confidence)
        else:
            output.right_contact_confidence = 0.0

        output.left_leg_speed = float(left_leg_speed)
        output.right_leg_speed = float(right_leg_speed)

        output.pelvis_roll = float(pelvis_message.roll)
        output.pelvis_pitch = float(pelvis_message.pitch)
        output.pelvis_stationary = bool(pelvis_message.stationary)

        output.synchronized_inputs = bool(synchronized_inputs)
        output.estimate_valid = bool(estimate_valid)

        output.evidence_mode = int(evidence_mode)
        output.candidate_sample_count = int(self.candidate_count)

        output.status_message = str(status_message)

        self.contact_publisher.publish(output)

        self.last_source_age_sec = float(source_age_sec)
        self.last_left_leg_speed = float(left_leg_speed)
        self.last_right_leg_speed = float(right_leg_speed)

        self.last_roll = float(pelvis_message.roll)
        self.last_pitch = float(pelvis_message.pitch)
        self.last_pelvis_stationary = bool(
            pelvis_message.stationary
        )

        self.last_synchronized_inputs = bool(synchronized_inputs)
        self.last_estimate_valid = bool(estimate_valid)
        self.last_evidence_mode = int(evidence_mode)
        self.last_status_message = str(status_message)

    def publish_invalid(
        self,
        pelvis_message: PelvisImuState,
        reason: str,
        source_stamp=None,
        source_nanoseconds: int = 0,
        source_age_sec: float = math.nan,
        left_leg_speed: float = math.nan,
        right_leg_speed: float = math.nan,
    ) -> None:
        """Publish an explicit invalid UNKNOWN support state."""

        self.committed_mode = ContactState.SUPPORT_UNKNOWN
        self.candidate_mode = ContactState.SUPPORT_UNKNOWN
        self.candidate_count = 0
        self.mode_enter_source_nanoseconds = source_nanoseconds

        if source_stamp is None:
            source_stamp = pelvis_message.source_stamp

        self.publish_contact_state(
            pelvis_message=pelvis_message,
            source_stamp=source_stamp,
            source_nanoseconds=source_nanoseconds,
            source_age_sec=source_age_sec,
            output_mode=ContactState.SUPPORT_UNKNOWN,
            evidence_mode=ContactState.EVIDENCE_NONE,
            left_confidence=0.0,
            right_confidence=0.0,
            left_leg_speed=left_leg_speed,
            right_leg_speed=right_leg_speed,
            synchronized_inputs=False,
            estimate_valid=False,
            status_message=reason,
        )

    def pelvis_imu_callback(
        self,
        pelvis_message: PelvisImuState,
    ) -> None:
        """
        Process each filtered pelvis message.

        PelvisImuState is the trigger because it already carries the
        synchronized source stamp inherited from HumanoidState.
        """

        try:
            if not self.configuration_valid:
                self.publish_invalid(
                    pelvis_message,
                    f'Configuration fault: {self.configuration_fault}',
                )
                return

            if self.latest_humanoid_state is None:
                self.publish_invalid(
                    pelvis_message,
                    'Waiting for HumanoidState input',
                )
                return

            humanoid_message = self.latest_humanoid_state

            humanoid_valid, humanoid_reason, velocity_by_name = (
                self.validate_humanoid_state(humanoid_message)
            )

            if not humanoid_valid:
                self.publish_invalid(
                    pelvis_message,
                    humanoid_reason,
                )
                return

            pelvis_valid, pelvis_reason = (
                self.validate_pelvis_state(pelvis_message)
            )

            if not pelvis_valid:
                self.publish_invalid(
                    pelvis_message,
                    pelvis_reason,
                )
                return

            humanoid_stamp = self.humanoid_source_stamp(
                humanoid_message
            )

            humanoid_nanoseconds = stamp_to_nanoseconds(
                humanoid_stamp
            )

            pelvis_nanoseconds = stamp_to_nanoseconds(
                pelvis_message.source_stamp
            )

            if (
                humanoid_nanoseconds <= 0
                or pelvis_nanoseconds <= 0
            ):
                self.publish_invalid(
                    pelvis_message,
                    'Input source timestamp is zero or invalid',
                )
                return

            input_skew_sec = abs(
                pelvis_nanoseconds - humanoid_nanoseconds
            ) * 1.0e-9

            self.last_input_skew_sec = input_skew_sec

            if input_skew_sec > self.max_input_skew_sec:
                self.publish_invalid(
                    pelvis_message,
                    (
                        'HumanoidState and PelvisImuState skew '
                        f'exceeds limit: {input_skew_sec:.6f} s'
                    ),
                    source_stamp=pelvis_message.source_stamp,
                    source_nanoseconds=pelvis_nanoseconds,
                    source_age_sec=pelvis_message.source_age_sec,
                )
                return

            current_nanoseconds = self.get_clock().now().nanoseconds

            if current_nanoseconds > 0:
                source_age_sec = (
                    current_nanoseconds - pelvis_nanoseconds
                ) * 1.0e-9
            else:
                source_age_sec = 0.0

            if source_age_sec > self.max_source_age_sec:
                self.publish_invalid(
                    pelvis_message,
                    (
                        'Contact-estimator source is stale: '
                        f'{source_age_sec:.6f} s'
                    ),
                    source_stamp=pelvis_message.source_stamp,
                    source_nanoseconds=pelvis_nanoseconds,
                    source_age_sec=source_age_sec,
                )
                return

            if source_age_sec < -self.future_tolerance_sec:
                self.publish_invalid(
                    pelvis_message,
                    (
                        'Contact-estimator source is in the future: '
                        f'{source_age_sec:.6f} s'
                    ),
                    source_stamp=pelvis_message.source_stamp,
                    source_nanoseconds=pelvis_nanoseconds,
                    source_age_sec=source_age_sec,
                )
                return

            left_leg_speed = self.leg_speed(
                velocity_by_name,
                LEFT_LEG_JOINTS,
            )

            right_leg_speed = self.leg_speed(
                velocity_by_name,
                RIGHT_LEG_JOINTS,
            )

            (
                candidate_mode,
                evidence_mode,
                left_confidence,
                right_confidence,
                candidate_reason,
            ) = self.classify_candidate(
                left_leg_speed,
                right_leg_speed,
                pelvis_message,
            )

            (
                output_mode,
                persistence_valid,
                persistence_reason,
            ) = self.apply_persistence(
                candidate_mode,
                pelvis_nanoseconds,
            )

            estimate_valid = (
                persistence_valid
                and output_mode != ContactState.SUPPORT_UNKNOWN
            )

            status_message = (
                f'{candidate_reason}; {persistence_reason}'
            )

            # While transition persistence is incomplete, no contact flags
            # are published even if candidate confidence is high.
            if not estimate_valid:
                published_left_confidence = 0.0
                published_right_confidence = 0.0
                published_evidence_mode = ContactState.EVIDENCE_NONE
            else:
                published_left_confidence = left_confidence
                published_right_confidence = right_confidence
                published_evidence_mode = evidence_mode

            self.publish_contact_state(
                pelvis_message=pelvis_message,
                source_stamp=pelvis_message.source_stamp,
                source_nanoseconds=pelvis_nanoseconds,
                source_age_sec=source_age_sec,
                output_mode=output_mode,
                evidence_mode=published_evidence_mode,
                left_confidence=published_left_confidence,
                right_confidence=published_right_confidence,
                left_leg_speed=left_leg_speed,
                right_leg_speed=right_leg_speed,
                synchronized_inputs=True,
                estimate_valid=estimate_valid,
                status_message=status_message,
            )

        except Exception as exception:
            self.get_logger().error(
                'Unhandled contact-state estimator exception: '
                f'{type(exception).__name__}: {exception}'
            )

            self.publish_invalid(
                pelvis_message,
                (
                    'Unhandled estimator exception: '
                    f'{type(exception).__name__}: {exception}'
                ),
            )

    def support_mode_name(self, mode: int) -> str:
        """Return a diagnostic name for a support-mode value."""

        names = {
            ContactState.SUPPORT_UNKNOWN: 'UNKNOWN',
            ContactState.SUPPORT_LEFT: 'LEFT',
            ContactState.SUPPORT_RIGHT: 'RIGHT',
            ContactState.SUPPORT_DOUBLE: 'DOUBLE',
            ContactState.SUPPORT_FLIGHT: 'FLIGHT',
        }

        return names.get(int(mode), f'INVALID_{mode}')

    def publish_diagnostics(self) -> None:
        """Publish estimator state and safety-relevant values."""

        diagnostic_array = DiagnosticArray()
        diagnostic_array.header.stamp = self.get_clock().now().to_msg()

        status = DiagnosticStatus()
        status.name = 'contact_state_estimator'
        status.hardware_id = 'kinematic_contact_abstraction'

        if not self.configuration_valid:
            status.level = DiagnosticStatus.ERROR
        elif self.last_estimate_valid:
            status.level = DiagnosticStatus.OK
        else:
            status.level = DiagnosticStatus.WARN

        status.message = self.last_status_message

        diagnostic_values = {
            'configuration_valid': self.configuration_valid,
            'support_mode': self.support_mode_name(
                self.committed_mode
            ),
            'candidate_mode': self.support_mode_name(
                self.candidate_mode
            ),
            'candidate_sample_count': self.candidate_count,
            'required_candidate_samples': (
                self.required_candidate_samples
            ),
            'left_leg_speed_rad_s': self.last_left_leg_speed,
            'right_leg_speed_rad_s': self.last_right_leg_speed,
            'pelvis_roll_rad': self.last_roll,
            'pelvis_pitch_rad': self.last_pitch,
            'pelvis_stationary': self.last_pelvis_stationary,
            'input_skew_sec': self.last_input_skew_sec,
            'source_age_sec': self.last_source_age_sec,
            'synchronized_inputs': self.last_synchronized_inputs,
            'estimate_valid': self.last_estimate_valid,
            'evidence_mode': self.last_evidence_mode,
            'humanoid_state_topic': self.humanoid_state_topic,
            'pelvis_imu_topic': self.pelvis_imu_topic,
            'output_topic': self.output_topic,
            'foot_ft_dependency': 'none',
            'force_z_dependency': 'none',
            'cop_dependency': 'none',
            'flight_inference_enabled': False,
        }

        status.values = [
            KeyValue(key=str(key), value=str(value))
            for key, value in diagnostic_values.items()
        ]

        diagnostic_array.status.append(status)
        self.diagnostic_publisher.publish(diagnostic_array)


def main(args=None) -> None:
    """
    Run the contact-state estimator with guarded ROS shutdown handling.

    The exact rclpy subscription take-message conversion RuntimeError is
    ignored only after the ROS context has entered shutdown. During normal
    runtime, the same exception is re-raised.
    """

    rclpy.init(args=args)

    node = ContactStateEstimator()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        # Normal terminal or ros2 launch SIGINT shutdown.
        pass

    except ExternalShutdownException:
        # The executor observed that the ROS context was shut down.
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
            # A second SIGINT may arrive during entity destruction.
            pass

        except RuntimeError:
            # Ignore cleanup-handle errors only after shutdown starts.
            if rclpy.ok():
                raise

        finally:
            if rclpy.ok():
                rclpy.shutdown()


if __name__ == '__main__':
    main()
