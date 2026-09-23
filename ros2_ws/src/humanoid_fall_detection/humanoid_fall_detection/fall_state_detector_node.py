#!/usr/bin/env python3

"""Canonical humanoid fall-state detector.

The classifier consumes FloatingBaseState and ContactState as one logical
measurement pair. The two upstream ROS topics can arrive a few milliseconds
apart even when they describe the same physical instant. Newly received
messages are therefore held in pending slots and are promoted to the
classifier only when their source timestamps satisfy the existing
``maximum_input_skew_sec`` contract.

Safety invariant:
    Pair buffering does not relax the configured skew or stale-data limits.
    The last accepted coherent pair is retained only while it remains fresh.
    If a compatible replacement pair does not arrive before either accepted
    input becomes stale, the existing fail-closed UNKNOWN behavior is used.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import acos
from math import asin
from math import atan2
from math import cos
from math import hypot
from math import isfinite
from math import sin
from math import sqrt
from math import tan
from typing import Optional
from typing import Tuple

import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from diagnostic_msgs.msg import DiagnosticStatus
from diagnostic_msgs.msg import KeyValue
from humanoid_control_msgs.msg import ContactState
from humanoid_control_msgs.msg import FallState
from humanoid_control_msgs.msg import FloatingBaseState
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy
from rclpy.qos import HistoryPolicy
from rclpy.qos import QoSProfile
from rclpy.qos import ReliabilityPolicy
from rclpy.executors import ExternalShutdownException


Quaternion = Tuple[float, float, float, float]
Vector3 = Tuple[float, float, float]


@dataclass(frozen=True)
class FallFeatures:
    """Validated physical features used by the classifier."""

    floating_stamp_ns: int
    contact_stamp_ns: int

    roll_rad: float
    pitch_rad: float
    tilt_rad: float

    roll_rate_rad_s: float
    pitch_rate_rad_s: float
    tilt_rate_rad_s: float
    tilt_change_rate_rad_s: float

    pelvis_height_m: float
    vertical_velocity_m_s: float

    support_mode: int
    left_contact: bool
    right_contact: bool


def stamp_to_nanoseconds(stamp) -> int:
    """Convert a ROS timestamp to nonnegative nanoseconds."""

    seconds = int(stamp.sec)
    nanoseconds = int(stamp.nanosec)

    if seconds < 0:
        raise ValueError(
            'Timestamp seconds must not be negative.'
        )

    if (
        nanoseconds < 0
        or nanoseconds >= 1_000_000_000
    ):
        raise ValueError(
            'Timestamp nanoseconds are invalid.'
        )

    return (
        seconds * 1_000_000_000
        + nanoseconds
    )


def finite_vector(values: Vector3) -> bool:
    """Return true when all vector components are finite."""

    return all(isfinite(value) for value in values)


def normalize_quaternion(
    quaternion: Quaternion,
    tolerance: float,
) -> Quaternion:
    """Validate and normalize one xyzw quaternion."""

    if not all(isfinite(value) for value in quaternion):
        raise ValueError(
            'Quaternion contains a non-finite component.'
        )

    x, y, z, w = quaternion

    norm = sqrt(
        x * x
        + y * y
        + z * z
        + w * w
    )

    if norm <= 1.0e-12:
        raise ValueError(
            'Quaternion norm is zero.'
        )

    if abs(norm - 1.0) > tolerance:
        raise ValueError(
            'Quaternion norm error exceeds limit: '
            f'norm={norm:.9f}, tolerance={tolerance:.9f}.'
        )

    normalized = (
        x / norm,
        y / norm,
        z / norm,
        w / norm,
    )

    # q and -q represent the same orientation. A positive w gives
    # deterministic diagnostic output where possible.
    if normalized[3] < 0.0:
        normalized = tuple(
            -value for value in normalized
        )

    return normalized  # type: ignore[return-value]


def quaternion_multiply(
    first: Quaternion,
    second: Quaternion,
) -> Quaternion:
    """Return first * second using xyzw ordering."""

    x1, y1, z1, w1 = first
    x2, y2, z2, w2 = second

    return (
        w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
        w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
        w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
        w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
    )


def quaternion_conjugate(
    quaternion: Quaternion,
) -> Quaternion:
    """Return the conjugate of one normalized quaternion."""

    x, y, z, w = quaternion
    return (-x, -y, -z, w)


def rotate_vector(
    quaternion: Quaternion,
    vector: Vector3,
) -> Vector3:
    """Rotate a vector by an xyzw quaternion."""

    vector_quaternion = (
        vector[0],
        vector[1],
        vector[2],
        0.0,
    )

    result = quaternion_multiply(
        quaternion_multiply(
            quaternion,
            vector_quaternion,
        ),
        quaternion_conjugate(quaternion),
    )

    return (
        result[0],
        result[1],
        result[2],
    )


def quaternion_to_roll_pitch(
    quaternion: Quaternion,
) -> Tuple[float, float]:
    """Convert an xyzw quaternion to ZYX roll and pitch."""

    x, y, z, w = quaternion

    sin_roll_cos_pitch = 2.0 * (
        w * x + y * z
    )
    cos_roll_cos_pitch = 1.0 - 2.0 * (
        x * x + y * y
    )

    roll = atan2(
        sin_roll_cos_pitch,
        cos_roll_cos_pitch,
    )

    sin_pitch = 2.0 * (
        w * y - z * x
    )
    sin_pitch = max(-1.0, min(1.0, sin_pitch))

    pitch = asin(sin_pitch)

    return roll, pitch


def euler_rates_from_body_rates(
    *,
    roll: float,
    pitch: float,
    body_rates: Vector3,
) -> Tuple[float, float]:
    """Convert body p/q/r into finite ZYX roll and pitch rates.

    Near the Euler singularity, body-axis p and q are retained rather
    than producing unbounded values. Fall classification itself uses
    the bounded body tilt-rate magnitude.
    """

    p_rate, q_rate, r_rate = body_rates
    pitch_cosine = cos(pitch)

    if abs(pitch_cosine) < 0.10:
        return p_rate, q_rate

    pitch_tangent = tan(pitch)

    roll_rate = (
        p_rate
        + sin(roll) * pitch_tangent * q_rate
        + cos(roll) * pitch_tangent * r_rate
    )

    pitch_rate = (
        cos(roll) * q_rate
        - sin(roll) * r_rate
    )

    if not (
        isfinite(roll_rate)
        and isfinite(pitch_rate)
    ):
        return p_rate, q_rate

    return roll_rate, pitch_rate


class FallStateDetectorNode(Node):
    """Classify canonical floating-base and contact states."""

    def __init__(self) -> None:
        super().__init__('fall_state_detector_node')

        self._declare_parameters()
        self._load_parameters()
        self._validate_parameters()

        input_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        output_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )

        diagnostic_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self._floating_message: Optional[
            FloatingBaseState
        ] = None
        self._contact_message: Optional[
            ContactState
        ] = None

        self._floating_receive_ns: Optional[int] = None
        self._contact_receive_ns: Optional[int] = None

        # ------------------------------------------------------------------
        # Coherent input-pair buffering
        # ------------------------------------------------------------------
        # ``_floating_message`` and ``_contact_message`` above are the last
        # accepted classifier pair. Newly arriving messages are held below
        # until both sides satisfy the existing maximum-input-skew contract.
        #
        # This prevents a normal callback-ordering sequence such as
        #   accepted: floating=100.000, contact=100.000
        #   new contact arrives at 100.054
        #   matching floating arrives moments later at 100.054
        # from exposing the temporary 54 ms "new/old" mismatch to the
        # classifier.
        #
        # The accepted pair is NOT refreshed by unmatched callbacks. If a
        # matching pair never arrives, its existing receive timestamps age
        # normally and the original stale-timeout logic still forces UNKNOWN.
        self._pending_floating_message: Optional[
            FloatingBaseState
        ] = None
        self._pending_contact_message: Optional[
            ContactState
        ] = None

        self._pending_floating_receive_ns: Optional[int] = None
        self._pending_contact_receive_ns: Optional[int] = None

        now_ns = self.get_clock().now().nanoseconds

        self._state = FallState.STATE_UNKNOWN
        self._candidate_state = FallState.STATE_UNKNOWN
        self._direction = FallState.DIRECTION_UNKNOWN
        self._candidate_direction = (
            FallState.DIRECTION_UNKNOWN
        )

        self._state_start_ns = now_ns
        self._candidate_start_ns = now_ns

        self._sequence = 0

        self._previous_feature_stamp_ns: Optional[int] = None
        self._previous_tilt_rad: Optional[float] = None
        self._last_tilt_change_rate_rad_s = 0.0

        self._last_output: Optional[FallState] = None
        self._last_reason = (
            'Waiting for floating-base and contact inputs.'
        )

        self.create_subscription(
            FloatingBaseState,
            self.floating_base_topic,
            self._floating_callback,
            input_qos,
        )

        self.create_subscription(
            ContactState,
            self.contact_topic,
            self._contact_callback,
            input_qos,
        )

        self._fall_publisher = self.create_publisher(
            FallState,
            self.fall_state_topic,
            output_qos,
        )

        self._diagnostic_publisher = self.create_publisher(
            DiagnosticArray,
            self.diagnostics_topic,
            diagnostic_qos,
        )

        self.create_timer(
            1.0 / self.evaluation_rate_hz,
            self._evaluate,
        )

        self.create_timer(
            1.0 / self.diagnostic_rate_hz,
            self._publish_diagnostics,
        )

        self.get_logger().info(
            'Fall-state detector ready: '
            f'{self.floating_base_topic} + '
            f'{self.contact_topic} -> '
            f'{self.fall_state_topic}; '
            f'evaluation_rate={self.evaluation_rate_hz:.1f} Hz'
        )

    def _declare_parameters(self) -> None:
        parameters = {
            'floating_base_topic':
                '/humanoid/state/floating_base',
            'contact_topic':
                '/humanoid/state/contact',
            'fall_state_topic':
                '/humanoid/state/fall',
            'diagnostics_topic':
                '/diagnostics',
            'expected_odom_frame_id':
                'odom',

            'evaluation_rate_hz':
                100.0,
            'diagnostic_rate_hz':
                10.0,

            'floating_base_stale_timeout_sec':
                0.15,
            'contact_stale_timeout_sec':
                0.15,
            'maximum_input_skew_sec':
                0.05,

            'quaternion_norm_tolerance':
                0.05,

            'upright_entry_tilt_rad':
                0.174533,
            'upright_exit_tilt_rad':
                0.261799,
            'upright_tilt_rate_max_rad_s':
                0.40,

            'falling_tilt_rad':
                0.523599,
            'falling_tilt_rate_rad_s':
                1.00,
            'downward_velocity_threshold_m_s':
                -0.30,

            'fallen_tilt_rad':
                1.047198,
            'fallen_without_height_tilt_rad':
                1.308997,
            'settled_tilt_rate_max_rad_s':
                0.25,

            'recovery_entry_tilt_rad':
                0.872665,
            'recovery_upright_tilt_rad':
                0.174533,
            'recovery_tilt_rate_max_rad_s':
                0.60,
            'recovery_min_tilt_decrease_rate_rad_s':
                0.05,

            'use_height_evidence':
                False,
            'standing_pelvis_height_m':
                0.596,
            'falling_height_drop_m':
                0.08,
            'fallen_height_drop_m':
                0.22,
            'recovery_height_drop_max_m':
                0.12,

            'direction_enabled':
                False,
            'forward_pitch_sign':
                1,
            'left_roll_sign':
                1,
            'direction_dominance_ratio':
                1.20,

            'startup_upright_duration_sec':
                0.50,
            'tilting_entry_duration_sec':
                0.10,
            'falling_entry_duration_sec':
                0.06,
            'fallen_entry_duration_sec':
                0.35,
            'recovering_entry_duration_sec':
                0.30,
            'upright_reentry_duration_sec':
                0.60,
            'tilting_recovery_duration_sec':
                0.25,
            'fall_arrest_duration_sec':
                0.20,
        }

        for name, value in parameters.items():
            self.declare_parameter(name, value)

    def _load_parameters(self) -> None:
        string_names = (
            'floating_base_topic',
            'contact_topic',
            'fall_state_topic',
            'diagnostics_topic',
            'expected_odom_frame_id',
        )

        boolean_names = (
            'use_height_evidence',
            'direction_enabled',
        )

        integer_names = (
            'forward_pitch_sign',
            'left_roll_sign',
        )

        for name in string_names:
            setattr(
                self,
                name,
                str(self.get_parameter(name).value),
            )

        for name in boolean_names:
            setattr(
                self,
                name,
                bool(self.get_parameter(name).value),
            )

        for name in integer_names:
            setattr(
                self,
                name,
                int(self.get_parameter(name).value),
            )

        all_names = [
            parameter.name
            for parameter in self._parameters.values()
        ]

        excluded = (
            set(string_names)
            | set(boolean_names)
            | set(integer_names)
            | {'use_sim_time'}
        )

        for name in all_names:
            if name in excluded:
                continue

            setattr(
                self,
                name,
                float(self.get_parameter(name).value),
            )

    def _validate_parameters(self) -> None:
        for name in (
            'floating_base_topic',
            'contact_topic',
            'fall_state_topic',
            'diagnostics_topic',
            'expected_odom_frame_id',
        ):
            if not getattr(self, name).strip():
                raise ValueError(
                    f'{name} must not be empty.'
                )

        if self.evaluation_rate_hz <= 0.0:
            raise ValueError(
                'evaluation_rate_hz must be positive.'
            )

        if not (
            0.0
            < self.diagnostic_rate_hz
            <= self.evaluation_rate_hz
        ):
            raise ValueError(
                'diagnostic_rate_hz must be positive and '
                'must not exceed evaluation_rate_hz.'
            )

        if not (
            0.0
            < self.upright_entry_tilt_rad
            < self.upright_exit_tilt_rad
            < self.falling_tilt_rad
            < self.fallen_tilt_rad
            < self.fallen_without_height_tilt_rad
        ):
            raise ValueError(
                'Tilt thresholds are not strictly ordered.'
            )

        if not (
            self.settled_tilt_rate_max_rad_s
            < self.upright_tilt_rate_max_rad_s
            < self.falling_tilt_rate_rad_s
        ):
            raise ValueError(
                'Angular-rate thresholds are not ordered.'
            )

        if self.downward_velocity_threshold_m_s >= 0.0:
            raise ValueError(
                'Downward velocity threshold must be negative.'
            )

        if (
            self.forward_pitch_sign not in (-1, 1)
            or self.left_roll_sign not in (-1, 1)
        ):
            raise ValueError(
                'Direction signs must equal -1 or 1.'
            )

        if self.direction_dominance_ratio < 1.0:
            raise ValueError(
                'direction_dominance_ratio must be >= 1.'
            )

        positive_parameters = (
            'floating_base_stale_timeout_sec',
            'contact_stale_timeout_sec',
            'maximum_input_skew_sec',
            'quaternion_norm_tolerance',
            'startup_upright_duration_sec',
            'tilting_entry_duration_sec',
            'falling_entry_duration_sec',
            'fallen_entry_duration_sec',
            'recovering_entry_duration_sec',
            'upright_reentry_duration_sec',
            'tilting_recovery_duration_sec',
            'fall_arrest_duration_sec',
            'recovery_min_tilt_decrease_rate_rad_s',
        )

        for name in positive_parameters:
            if getattr(self, name) <= 0.0:
                raise ValueError(
                    f'{name} must be positive.'
                )

    def _floating_callback(
        self,
        message: FloatingBaseState,
    ) -> None:
        """Queue a floating-base sample and attempt coherent pair promotion."""

        # Do not independently overwrite the accepted floating input. A new
        # floating sample is used only after a compatible contact sample is
        # available, preventing transient new/old pairing in _evaluate().
        self._pending_floating_message = message
        self._pending_floating_receive_ns = (
            self.get_clock().now().nanoseconds
        )

        self._try_promote_synchronized_pair()

    def _contact_callback(
        self,
        message: ContactState,
    ) -> None:
        """Queue a contact sample and attempt coherent pair promotion."""

        # Contact input follows the same rule as floating-base input: it must
        # form one timestamp-coherent pair before becoming classifier state.
        self._pending_contact_message = message
        self._pending_contact_receive_ns = (
            self.get_clock().now().nanoseconds
        )

        self._try_promote_synchronized_pair()

    def _try_promote_synchronized_pair(
        self,
    ) -> None:
        """Atomically promote one valid floating-base/contact input pair.

        Both pending samples must exist, have valid non-zero source stamps,
        and satisfy ``maximum_input_skew_sec``. The threshold is deliberately
        not widened here.

        If the current pending pair is too far apart, it remains pending until
        a newer callback replaces one side and makes a legal pair. Meanwhile,
        the classifier keeps using the last accepted coherent pair only while
        that pair remains fresh. Thus genuine missing/stale data still reaches
        the existing fail-closed UNKNOWN path.
        """

        if (
            self._pending_floating_message is None
            or self._pending_contact_message is None
        ):
            return

        try:
            floating_stamp_ns = stamp_to_nanoseconds(
                self._pending_floating_message.header.stamp
            )
            contact_stamp_ns = stamp_to_nanoseconds(
                self._pending_contact_message.source_stamp
            )
        except ValueError:
            # Invalid pending data never displaces a previously accepted pair.
            return

        if (
            floating_stamp_ns <= 0
            or contact_stamp_ns <= 0
        ):
            return

        input_skew_sec = abs(
            floating_stamp_ns - contact_stamp_ns
        ) * 1.0e-9

        if input_skew_sec > self.maximum_input_skew_sec:
            # Preserve the strict safety threshold. Wait for the companion
            # stream to catch up rather than publishing an artificial UNKNOWN
            # caused only by callback arrival order.
            return

        # Both messages satisfy the existing synchronization contract.
        # Promote them together so _evaluate() never sees an intermediate
        # "new floating / old contact" or "old floating / new contact" pair.
        self._floating_message = (
            self._pending_floating_message
        )
        self._floating_receive_ns = (
            self._pending_floating_receive_ns
        )

        self._contact_message = (
            self._pending_contact_message
        )
        self._contact_receive_ns = (
            self._pending_contact_receive_ns
        )

        # Require a new sample from both sources before another promotion.
        # This avoids repeatedly pairing one new stream sample with the same
        # previously used companion message.
        self._pending_floating_message = None
        self._pending_floating_receive_ns = None
        self._pending_contact_message = None
        self._pending_contact_receive_ns = None

    @staticmethod
    def _age_sec(
        now_ns: int,
        receive_ns: Optional[int],
    ) -> float:
        if receive_ns is None:
            return 0.0

        delta_ns = now_ns - receive_ns

        if delta_ns < 0:
            return 0.0

        return delta_ns * 1.0e-9

    def _validate_floating(
        self,
        message: FloatingBaseState,
        fresh: bool,
    ) -> Tuple[bool, str]:
        if not fresh:
            return False, 'Floating-base input is stale.'

        if (
            message.header.frame_id
            != self.expected_odom_frame_id
        ):
            return (
                False,
                'Floating-base frame mismatch: '
                f'detected={message.header.frame_id!r}, '
                f'expected={self.expected_odom_frame_id!r}.',
            )

        required_flags = (
            message.orientation_valid,
            message.angular_velocity_valid,
            message.timing_valid,
        )

        if not all(required_flags):
            return (
                False,
                'Required floating-base orientation, angular-velocity, '
                'or timing validity is false.',
            )

        if (
            self.use_height_evidence
            and not message.height_valid
        ):
            return (
                False,
                'Height evidence is enabled but '
                'FloatingBaseState.height_valid is false.',
            )

        try:
            stamp_ns = stamp_to_nanoseconds(
                message.header.stamp
            )
        except ValueError as error:
            return False, str(error)

        if stamp_ns <= 0:
            return (
                False,
                'Floating-base source timestamp is zero.',
            )

        return True, 'Floating-base input is valid.'

    def _validate_contact(
        self,
        message: ContactState,
        fresh: bool,
    ) -> Tuple[bool, str]:
        if not fresh:
            return False, 'Contact input is stale.'

        if not message.estimate_valid:
            return (
                False,
                'ContactState.estimate_valid is false.',
            )

        if not message.synchronized_inputs:
            return (
                False,
                'ContactState.synchronized_inputs is false.',
            )

        try:
            stamp_ns = stamp_to_nanoseconds(
                message.source_stamp
            )
        except ValueError as error:
            return False, str(error)

        if stamp_ns <= 0:
            return (
                False,
                'Contact source timestamp is zero.',
            )

        supported_modes = {
            int(ContactState.SUPPORT_LEFT),
            int(ContactState.SUPPORT_RIGHT),
            int(ContactState.SUPPORT_DOUBLE),
        }

        if hasattr(ContactState, 'SUPPORT_FLIGHT'):
            supported_modes.add(
                int(ContactState.SUPPORT_FLIGHT)
            )

        support_mode = int(message.support_mode)

        if support_mode not in supported_modes:
            return (
                False,
                'Contact support mode is not accepted: '
                f'{support_mode}.',
            )

        expected_contacts = {
            int(ContactState.SUPPORT_LEFT):
                (True, False),
            int(ContactState.SUPPORT_RIGHT):
                (False, True),
            int(ContactState.SUPPORT_DOUBLE):
                (True, True),
        }

        if hasattr(ContactState, 'SUPPORT_FLIGHT'):
            expected_contacts[
                int(ContactState.SUPPORT_FLIGHT)
            ] = (False, False)

        expected = expected_contacts[support_mode]
        detected = (
            bool(message.left_contact),
            bool(message.right_contact),
        )

        if detected != expected:
            return (
                False,
                'Contact flags contradict support mode: '
                f'mode={support_mode}, '
                f'contacts={detected}, '
                f'expected={expected}.',
            )

        return True, 'Contact input is valid.'

    def _extract_features(
        self,
        floating: FloatingBaseState,
        contact: ContactState,
    ) -> FallFeatures:
        base_pose = (
            floating
            .base_footprint_pose_in_odom
            .pose
        )
        pelvis_relative_pose = (
            floating
            .pelvis_pose_in_base_footprint
            .pose
        )
        pelvis_twist = (
            floating
            .pelvis_twist_in_pelvis
            .twist
        )

        base_quaternion = normalize_quaternion(
            (
                float(base_pose.orientation.x),
                float(base_pose.orientation.y),
                float(base_pose.orientation.z),
                float(base_pose.orientation.w),
            ),
            self.quaternion_norm_tolerance,
        )

        relative_quaternion = normalize_quaternion(
            (
                float(
                    pelvis_relative_pose.orientation.x
                ),
                float(
                    pelvis_relative_pose.orientation.y
                ),
                float(
                    pelvis_relative_pose.orientation.z
                ),
                float(
                    pelvis_relative_pose.orientation.w
                ),
            ),
            self.quaternion_norm_tolerance,
        )

        pelvis_quaternion = normalize_quaternion(
            quaternion_multiply(
                base_quaternion,
                relative_quaternion,
            ),
            self.quaternion_norm_tolerance,
        )

        relative_position = (
            float(pelvis_relative_pose.position.x),
            float(pelvis_relative_pose.position.y),
            float(pelvis_relative_pose.position.z),
        )
        base_position = (
            float(base_pose.position.x),
            float(base_pose.position.y),
            float(base_pose.position.z),
        )

        if not (
            finite_vector(relative_position)
            and finite_vector(base_position)
        ):
            raise ValueError(
                'Pelvis position contains a non-finite value.'
            )

        rotated_relative_position = rotate_vector(
            base_quaternion,
            relative_position,
        )

        pelvis_position_odom = (
            base_position[0]
            + rotated_relative_position[0],
            base_position[1]
            + rotated_relative_position[1],
            base_position[2]
            + rotated_relative_position[2],
        )

        body_linear_velocity = (
            float(pelvis_twist.linear.x),
            float(pelvis_twist.linear.y),
            float(pelvis_twist.linear.z),
        )
        body_angular_velocity = (
            float(pelvis_twist.angular.x),
            float(pelvis_twist.angular.y),
            float(pelvis_twist.angular.z),
        )

        if not (
            finite_vector(body_linear_velocity)
            and finite_vector(body_angular_velocity)
        ):
            raise ValueError(
                'Pelvis twist contains a non-finite value.'
            )

        linear_velocity_odom = rotate_vector(
            pelvis_quaternion,
            body_linear_velocity,
        )

        roll_rad, pitch_rad = (
            quaternion_to_roll_pitch(
                pelvis_quaternion
            )
        )

        pelvis_vertical_odom = rotate_vector(
            pelvis_quaternion,
            (0.0, 0.0, 1.0),
        )

        vertical_dot = max(
            -1.0,
            min(1.0, pelvis_vertical_odom[2]),
        )
        tilt_rad = acos(vertical_dot)

        roll_rate, pitch_rate = (
            euler_rates_from_body_rates(
                roll=roll_rad,
                pitch=pitch_rad,
                body_rates=body_angular_velocity,
            )
        )

        tilt_rate = hypot(
            body_angular_velocity[0],
            body_angular_velocity[1],
        )

        floating_stamp_ns = stamp_to_nanoseconds(
            floating.header.stamp
        )
        contact_stamp_ns = stamp_to_nanoseconds(
            contact.source_stamp
        )

        tilt_change_rate = (
            self._last_tilt_change_rate_rad_s
        )

        if (
            self._previous_feature_stamp_ns is not None
            and self._previous_tilt_rad is not None
            and floating_stamp_ns
            > self._previous_feature_stamp_ns
        ):
            dt_sec = (
                floating_stamp_ns
                - self._previous_feature_stamp_ns
            ) * 1.0e-9

            if dt_sec > 0.0:
                tilt_change_rate = (
                    tilt_rad
                    - self._previous_tilt_rad
                ) / dt_sec

        if (
            self._previous_feature_stamp_ns
            != floating_stamp_ns
        ):
            self._previous_feature_stamp_ns = (
                floating_stamp_ns
            )
            self._previous_tilt_rad = tilt_rad
            self._last_tilt_change_rate_rad_s = (
                tilt_change_rate
            )

        return FallFeatures(
            floating_stamp_ns=floating_stamp_ns,
            contact_stamp_ns=contact_stamp_ns,
            roll_rad=roll_rad,
            pitch_rad=pitch_rad,
            tilt_rad=tilt_rad,
            roll_rate_rad_s=roll_rate,
            pitch_rate_rad_s=pitch_rate,
            tilt_rate_rad_s=tilt_rate,
            tilt_change_rate_rad_s=tilt_change_rate,
            pelvis_height_m=pelvis_position_odom[2],
            vertical_velocity_m_s=linear_velocity_odom[2],
            support_mode=int(contact.support_mode),
            left_contact=bool(contact.left_contact),
            right_contact=bool(contact.right_contact),
        )

    def _is_flight(self, support_mode: int) -> bool:
        return (
            hasattr(ContactState, 'SUPPORT_FLIGHT')
            and support_mode
            == int(ContactState.SUPPORT_FLIGHT)
        )

    def _has_support(self, support_mode: int) -> bool:
        return support_mode in (
            int(ContactState.SUPPORT_LEFT),
            int(ContactState.SUPPORT_RIGHT),
            int(ContactState.SUPPORT_DOUBLE),
        )

    def _height_drop(
        self,
        features: FallFeatures,
    ) -> float:
        return (
            self.standing_pelvis_height_m
            - features.pelvis_height_m
        )

    def _classify_direction(
        self,
        features: FallFeatures,
    ) -> int:
        if not self.direction_enabled:
            return FallState.DIRECTION_UNKNOWN

        pitch_evidence = (
            features.pitch_rad
            * self.forward_pitch_sign
        )
        roll_evidence = (
            features.roll_rad
            * self.left_roll_sign
        )

        absolute_pitch = abs(pitch_evidence)
        absolute_roll = abs(roll_evidence)

        if (
            absolute_pitch
            >= self.direction_dominance_ratio
            * absolute_roll
        ):
            if pitch_evidence >= 0.0:
                return FallState.DIRECTION_FORWARD

            return FallState.DIRECTION_BACKWARD

        if (
            absolute_roll
            >= self.direction_dominance_ratio
            * absolute_pitch
        ):
            if roll_evidence >= 0.0:
                return FallState.DIRECTION_LEFT

            return FallState.DIRECTION_RIGHT

        return FallState.DIRECTION_UNKNOWN

    def _classify_candidate(
        self,
        features: FallFeatures,
    ) -> Tuple[int, int, str]:
        support_available = self._has_support(
            features.support_mode
        )

        height_drop = self._height_drop(features)

        if self.use_height_evidence:
            fallen_evidence = (
                features.tilt_rad
                >= self.fallen_tilt_rad
                and height_drop
                >= self.fallen_height_drop_m
                and features.tilt_rate_rad_s
                <= self.settled_tilt_rate_max_rad_s
            )
        else:
            fallen_evidence = (
                features.tilt_rad
                >= self.fallen_without_height_tilt_rad
                and features.tilt_rate_rad_s
                <= self.settled_tilt_rate_max_rad_s
            )

        primary_falling = (
            features.tilt_rad
            >= self.falling_tilt_rad
            and features.tilt_rate_rad_s
            >= self.falling_tilt_rate_rad_s
        )

        secondary_falling = (
            features.tilt_rad
            >= self.upright_exit_tilt_rad
            and self._is_flight(features.support_mode)
            and features.vertical_velocity_m_s
            <= self.downward_velocity_threshold_m_s
        )

        falling_evidence = (
            primary_falling
            or secondary_falling
        )

        upright_evidence = (
            features.tilt_rad
            <= self.upright_entry_tilt_rad
            and features.tilt_rate_rad_s
            <= self.upright_tilt_rate_max_rad_s
            and support_available
        )

        tilting_evidence = (
            features.tilt_rad
            >= self.upright_exit_tilt_rad
            or features.tilt_rate_rad_s
            > self.upright_tilt_rate_max_rad_s
            or not support_available
        )

        recovery_height_ok = (
            not self.use_height_evidence
            or height_drop
            <= self.recovery_height_drop_max_m
        )

        recovery_evidence = (
            self._state
            == FallState.STATE_FALLEN
            and features.tilt_rad
            <= self.recovery_entry_tilt_rad
            and features.tilt_rate_rad_s
            <= self.recovery_tilt_rate_max_rad_s
            and features.tilt_change_rate_rad_s
            <= -self.recovery_min_tilt_decrease_rate_rad_s
            and recovery_height_ok
        )

        direction = self._classify_direction(
            features
        )

        if self._state == FallState.STATE_FALLEN:
            if recovery_evidence:
                return (
                    FallState.STATE_RECOVERING,
                    self._direction,
                    'Tilt is decreasing after a committed '
                    'fallen state.',
                )

            return (
                FallState.STATE_FALLEN,
                self._direction,
                'Fallen state retained until qualified '
                'recovery evidence appears.',
            )

        if self._state == FallState.STATE_RECOVERING:
            if fallen_evidence:
                return (
                    FallState.STATE_FALLEN,
                    self._direction,
                    'Recovery lost; fallen evidence returned.',
                )

            if upright_evidence:
                return (
                    FallState.STATE_UPRIGHT,
                    FallState.DIRECTION_NONE,
                    'Stable upright evidence detected '
                    'during recovery.',
                )

            if tilting_evidence:
                return (
                    FallState.STATE_TILTING,
                    direction,
                    'Recovery remains outside the '
                    'upright region.',
                )

            return (
                FallState.STATE_RECOVERING,
                self._direction,
                'Recovery remains in progress.',
            )

        if self._state == FallState.STATE_FALLING:
            if fallen_evidence:
                return (
                    FallState.STATE_FALLEN,
                    direction,
                    'Large settled tilt indicates '
                    'a fallen condition.',
                )

            if falling_evidence:
                return (
                    FallState.STATE_FALLING,
                    direction,
                    'Active fall evidence persists.',
                )

            return (
                FallState.STATE_TILTING,
                direction,
                'Active fall evidence stopped; '
                'fall arrest is being evaluated.',
            )

        if fallen_evidence:
            return (
                FallState.STATE_FALLEN,
                direction,
                'Large persistent settled tilt indicates '
                'a fallen condition.',
            )

        if falling_evidence:
            return (
                FallState.STATE_FALLING,
                direction,
                'Tilt and motion indicate an active fall.',
            )

        if tilting_evidence:
            return (
                FallState.STATE_TILTING,
                direction,
                'Robot is outside the stable upright region.',
            )

        if upright_evidence:
            return (
                FallState.STATE_UPRIGHT,
                FallState.DIRECTION_NONE,
                'Robot is upright with valid support.',
            )

        if self._state in (
            FallState.STATE_UPRIGHT,
            FallState.STATE_TILTING,
        ):
            return (
                self._state,
                self._direction,
                'Measurements remain inside the '
                'state hysteresis region.',
            )

        return (
            FallState.STATE_UNKNOWN,
            FallState.DIRECTION_UNKNOWN,
            'Valid measurements are presently ambiguous.',
        )

    def _transition_allowed(
        self,
        source_state: int,
        target_state: int,
    ) -> bool:
        if source_state == target_state:
            return True

        allowed = {
            FallState.STATE_UNKNOWN: {
                FallState.STATE_UPRIGHT,
                FallState.STATE_TILTING,
                FallState.STATE_FALLING,
                FallState.STATE_FALLEN,
            },
            FallState.STATE_UPRIGHT: {
                FallState.STATE_UNKNOWN,
                FallState.STATE_TILTING,
                FallState.STATE_FALLING,
                FallState.STATE_FALLEN,
            },
            FallState.STATE_TILTING: {
                FallState.STATE_UNKNOWN,
                FallState.STATE_UPRIGHT,
                FallState.STATE_FALLING,
                FallState.STATE_FALLEN,
            },
            FallState.STATE_FALLING: {
                FallState.STATE_UNKNOWN,
                FallState.STATE_TILTING,
                FallState.STATE_FALLEN,
            },
            FallState.STATE_FALLEN: {
                FallState.STATE_UNKNOWN,
                FallState.STATE_RECOVERING,
            },
            FallState.STATE_RECOVERING: {
                FallState.STATE_UNKNOWN,
                FallState.STATE_UPRIGHT,
                FallState.STATE_TILTING,
                FallState.STATE_FALLEN,
            },
        }

        return target_state in allowed.get(
            source_state,
            set(),
        )

    def _required_persistence(
        self,
        target_state: int,
    ) -> float:
        if target_state == FallState.STATE_UNKNOWN:
            return 0.0

        if target_state == FallState.STATE_UPRIGHT:
            if self._state == FallState.STATE_UNKNOWN:
                return self.startup_upright_duration_sec

            return self.upright_reentry_duration_sec

        if target_state == FallState.STATE_TILTING:
            if self._state == FallState.STATE_FALLING:
                return self.fall_arrest_duration_sec

            if self._state == FallState.STATE_RECOVERING:
                return self.tilting_recovery_duration_sec

            return self.tilting_entry_duration_sec

        if target_state == FallState.STATE_FALLING:
            return self.falling_entry_duration_sec

        if target_state == FallState.STATE_FALLEN:
            return self.fallen_entry_duration_sec

        if target_state == FallState.STATE_RECOVERING:
            return self.recovering_entry_duration_sec

        raise ValueError(
            f'Unsupported target state: {target_state}.'
        )

    def _force_unknown(
        self,
        now_ns: int,
    ) -> None:
        if self._state != FallState.STATE_UNKNOWN:
            self._state = FallState.STATE_UNKNOWN
            self._state_start_ns = now_ns

        self._candidate_state = FallState.STATE_UNKNOWN
        self._candidate_start_ns = now_ns
        self._direction = FallState.DIRECTION_UNKNOWN
        self._candidate_direction = (
            FallState.DIRECTION_UNKNOWN
        )

    def _update_state_machine(
        self,
        *,
        desired_state: int,
        desired_direction: int,
        now_ns: int,
    ) -> bool:
        """Update candidate and committed state.

        Returns true only when a committed transition occurs.
        """

        if desired_state == FallState.STATE_UNKNOWN:
            changed = (
                self._state != FallState.STATE_UNKNOWN
            )
            self._force_unknown(now_ns)
            return changed

        if desired_state == self._state:
            self._candidate_state = self._state
            self._candidate_start_ns = self._state_start_ns

            if self._state == FallState.STATE_UPRIGHT:
                self._direction = FallState.DIRECTION_NONE
            elif (
                desired_direction
                != FallState.DIRECTION_UNKNOWN
            ):
                self._direction = desired_direction

            self._candidate_direction = self._direction
            return False

        if desired_state != self._candidate_state:
            self._candidate_state = desired_state
            self._candidate_direction = desired_direction
            self._candidate_start_ns = now_ns
            return False

        candidate_age_sec = max(
            0.0,
            (
                now_ns
                - self._candidate_start_ns
            ) * 1.0e-9,
        )

        required = self._required_persistence(
            desired_state
        )

        if candidate_age_sec < required:
            return False

        if not self._transition_allowed(
            self._state,
            desired_state,
        ):
            self.get_logger().error(
                'Rejected forbidden fall-state transition: '
                f'{self._state_name(self._state)} -> '
                f'{self._state_name(desired_state)}'
            )
            return False

        self._state = desired_state
        self._state_start_ns = now_ns

        if desired_state == FallState.STATE_UPRIGHT:
            self._direction = FallState.DIRECTION_NONE
        elif desired_state == FallState.STATE_UNKNOWN:
            self._direction = FallState.DIRECTION_UNKNOWN
        else:
            self._direction = desired_direction

        self._candidate_state = desired_state
        self._candidate_direction = self._direction
        self._candidate_start_ns = now_ns

        return True

    @staticmethod
    def _state_name(state: int) -> str:
        names = {
            FallState.STATE_UNKNOWN:
                'UNKNOWN',
            FallState.STATE_UPRIGHT:
                'UPRIGHT',
            FallState.STATE_TILTING:
                'TILTING',
            FallState.STATE_FALLING:
                'FALLING',
            FallState.STATE_FALLEN:
                'FALLEN',
            FallState.STATE_RECOVERING:
                'RECOVERING',
        }

        return names.get(state, f'INVALID_{state}')

    def _populate_common_output(
        self,
        *,
        output: FallState,
        now_ns: int,
        floating_age_sec: float,
        contact_age_sec: float,
        floating_fresh: bool,
        contact_fresh: bool,
    ) -> None:
        output.header.stamp = (
            self.get_clock().now().to_msg()
        )
        output.header.frame_id = (
            self.expected_odom_frame_id
        )

        output.sequence = self._sequence
        self._sequence = (
            self._sequence + 1
        ) & 0xFFFFFFFF

        output.floating_base_age_sec = (
            floating_age_sec
        )
        output.contact_age_sec = contact_age_sec

        output.state = self._state
        output.candidate_state = (
            self._candidate_state
        )
        output.direction = self._direction

        output.state_age_sec = max(
            0.0,
            (
                now_ns - self._state_start_ns
            ) * 1.0e-9,
        )

        output.candidate_age_sec = max(
            0.0,
            (
                now_ns - self._candidate_start_ns
            ) * 1.0e-9,
        )

        output.floating_base_fresh = (
            floating_fresh
        )
        output.contact_fresh = contact_fresh

    def _evaluate(self) -> None:
        now_ns = self.get_clock().now().nanoseconds

        # Ages are computed from the accepted coherent pair only. An unmatched
        # pending callback cannot make old accepted data look artificially
        # fresh, preserving the original stale-data safety behavior.
        floating_age_sec = self._age_sec(
            now_ns,
            self._floating_receive_ns,
        )
        contact_age_sec = self._age_sec(
            now_ns,
            self._contact_receive_ns,
        )

        floating_fresh = (
            self._floating_receive_ns is not None
            and now_ns >= self._floating_receive_ns
            and floating_age_sec
            <= self.floating_base_stale_timeout_sec
        )
        contact_fresh = (
            self._contact_receive_ns is not None
            and now_ns >= self._contact_receive_ns
            and contact_age_sec
            <= self.contact_stale_timeout_sec
        )

        output = FallState()

        self._populate_common_output(
            output=output,
            now_ns=now_ns,
            floating_age_sec=floating_age_sec,
            contact_age_sec=contact_age_sec,
            floating_fresh=floating_fresh,
            contact_fresh=contact_fresh,
        )

        if (
            self._floating_message is None
            or self._contact_message is None
        ):
            self._force_unknown(now_ns)

            output.state = self._state
            output.candidate_state = (
                self._candidate_state
            )
            output.direction = self._direction
            output.state_age_sec = max(
                0.0,
                (
                    now_ns - self._state_start_ns
                ) * 1.0e-9,
            )
            output.candidate_age_sec = 0.0
            output.status_message = (
                'Waiting for floating-base '
                'and contact inputs.'
            )

            self._last_reason = output.status_message
            self._fall_publisher.publish(output)
            self._last_output = output
            return

        floating = self._floating_message
        contact = self._contact_message

        output.floating_base_stamp = (
            floating.header.stamp
        )
        output.contact_stamp = contact.source_stamp

        floating_valid, floating_reason = (
            self._validate_floating(
                floating,
                floating_fresh,
            )
        )
        contact_valid, contact_reason = (
            self._validate_contact(
                contact,
                contact_fresh,
            )
        )

        output.floating_base_valid = floating_valid
        output.contact_valid = contact_valid

        input_skew_sec = 0.0
        inputs_synchronized = False

        # Defense in depth: pair promotion already enforces the same skew
        # limit, but the accepted pair is checked again here. This original
        # fail-closed guard is intentionally preserved.
        try:
            floating_stamp_ns = stamp_to_nanoseconds(
                floating.header.stamp
            )
            contact_stamp_ns = stamp_to_nanoseconds(
                contact.source_stamp
            )

            input_skew_sec = abs(
                floating_stamp_ns - contact_stamp_ns
            ) * 1.0e-9

            inputs_synchronized = (
                floating_stamp_ns > 0
                and contact_stamp_ns > 0
                and input_skew_sec
                <= self.maximum_input_skew_sec
            )
        except ValueError:
            inputs_synchronized = False

        output.input_skew_sec = input_skew_sec
        output.inputs_synchronized = (
            inputs_synchronized
        )

        if not floating_valid:
            self._force_unknown(now_ns)
            reason = floating_reason
            features = None
        elif not contact_valid:
            self._force_unknown(now_ns)
            reason = contact_reason
            features = None
        elif not inputs_synchronized:
            self._force_unknown(now_ns)
            reason = (
                'Floating-base and contact timestamp '
                'skew exceeded the configured limit: '
                f'{input_skew_sec:.6f} s.'
            )
            features = None
        else:
            try:
                features = self._extract_features(
                    floating,
                    contact,
                )
                reason = ''
            except ValueError as error:
                self._force_unknown(now_ns)
                features = None
                reason = (
                    'Feature extraction failed: '
                    f'{error}'
                )

        if features is None:
            output.state = self._state
            output.candidate_state = (
                self._candidate_state
            )
            output.direction = self._direction
            output.state_age_sec = max(
                0.0,
                (
                    now_ns - self._state_start_ns
                ) * 1.0e-9,
            )
            output.candidate_age_sec = 0.0
            output.estimate_valid = False
            output.status_message = reason

            self._last_reason = reason
            self._fall_publisher.publish(output)
            self._last_output = output
            return

        desired_state, desired_direction, reason = (
            self._classify_candidate(features)
        )

        transitioned = self._update_state_machine(
            desired_state=desired_state,
            desired_direction=desired_direction,
            now_ns=now_ns,
        )

        output.state = self._state
        output.candidate_state = (
            self._candidate_state
        )
        output.direction = self._direction

        output.state_age_sec = max(
            0.0,
            (
                now_ns - self._state_start_ns
            ) * 1.0e-9,
        )
        output.candidate_age_sec = max(
            0.0,
            (
                now_ns - self._candidate_start_ns
            ) * 1.0e-9,
        )

        output.pelvis_roll_rad = features.roll_rad
        output.pelvis_pitch_rad = features.pitch_rad
        output.pelvis_tilt_rad = features.tilt_rad

        output.roll_rate_rad_s = (
            features.roll_rate_rad_s
        )
        output.pitch_rate_rad_s = (
            features.pitch_rate_rad_s
        )
        output.tilt_rate_rad_s = (
            features.tilt_rate_rad_s
        )

        output.pelvis_height_m = (
            features.pelvis_height_m
        )
        output.vertical_velocity_m_s = (
            features.vertical_velocity_m_s
        )

        output.support_mode = features.support_mode
        output.left_contact = features.left_contact
        output.right_contact = features.right_contact

        output.floating_base_valid = True
        output.contact_valid = True
        output.inputs_synchronized = True
        output.estimate_valid = True

        if self._state != desired_state:
            required = self._required_persistence(
                desired_state
            )

            output.status_message = (
                f'Committed {self._state_name(self._state)}; '
                f'candidate '
                f'{self._state_name(desired_state)} '
                f'pending '
                f'{output.candidate_age_sec:.3f}/'
                f'{required:.3f} s: {reason}'
            )
        else:
            output.status_message = reason

        if transitioned:
            self.get_logger().warn(
                'Fall-state transition: '
                f'state={self._state_name(self._state)} '
                f'direction={self._direction} '
                f'tilt={features.tilt_rad:.6f} rad '
                f'tilt_rate='
                f'{features.tilt_rate_rad_s:.6f} rad/s'
            )

        self._last_reason = output.status_message
        self._fall_publisher.publish(output)
        self._last_output = output

    def _publish_diagnostics(self) -> None:
        now = self.get_clock().now()

        array = DiagnosticArray()
        array.header.stamp = now.to_msg()

        status = DiagnosticStatus()
        status.name = 'humanoid/fall_state_detector'
        status.hardware_id = 'humanoid_state_estimation'

        output = self._last_output

        if output is None:
            status.level = DiagnosticStatus.WARN
            status.message = (
                'Waiting for first evaluation.'
            )
            array.status = [status]
            self._diagnostic_publisher.publish(array)
            return

        if not output.estimate_valid:
            no_input = (
                self._floating_message is None
                or self._contact_message is None
            )

            status.level = (
                DiagnosticStatus.WARN
                if no_input
                else DiagnosticStatus.ERROR
            )
        elif output.state == FallState.STATE_UPRIGHT:
            status.level = DiagnosticStatus.OK
        elif output.state in (
            FallState.STATE_TILTING,
            FallState.STATE_RECOVERING,
        ):
            status.level = DiagnosticStatus.WARN
        else:
            status.level = DiagnosticStatus.ERROR

        status.message = output.status_message

        status.values = [
            KeyValue(
                key='state',
                value=self._state_name(output.state),
            ),
            KeyValue(
                key='candidate_state',
                value=self._state_name(
                    output.candidate_state
                ),
            ),
            KeyValue(
                key='direction',
                value=str(output.direction),
            ),
            KeyValue(
                key='estimate_valid',
                value=str(output.estimate_valid),
            ),
            KeyValue(
                key='floating_base_age_sec',
                value=(
                    f'{output.floating_base_age_sec:.6f}'
                ),
            ),
            KeyValue(
                key='contact_age_sec',
                value=(
                    f'{output.contact_age_sec:.6f}'
                ),
            ),
            KeyValue(
                key='input_skew_sec',
                value=f'{output.input_skew_sec:.6f}',
            ),
            KeyValue(
                key='pelvis_roll_rad',
                value=f'{output.pelvis_roll_rad:.6f}',
            ),
            KeyValue(
                key='pelvis_pitch_rad',
                value=f'{output.pelvis_pitch_rad:.6f}',
            ),
            KeyValue(
                key='pelvis_tilt_rad',
                value=f'{output.pelvis_tilt_rad:.6f}',
            ),
            KeyValue(
                key='tilt_rate_rad_s',
                value=f'{output.tilt_rate_rad_s:.6f}',
            ),
            KeyValue(
                key='tilt_change_rate_rad_s',
                value=(
                    f'{self._last_tilt_change_rate_rad_s:.6f}'
                ),
            ),
            KeyValue(
                key='pelvis_height_m',
                value=f'{output.pelvis_height_m:.6f}',
            ),
            KeyValue(
                key='vertical_velocity_m_s',
                value=(
                    f'{output.vertical_velocity_m_s:.6f}'
                ),
            ),
            KeyValue(
                key='support_mode',
                value=str(output.support_mode),
            ),
            KeyValue(
                key='state_age_sec',
                value=f'{output.state_age_sec:.6f}',
            ),
            KeyValue(
                key='candidate_age_sec',
                value=f'{output.candidate_age_sec:.6f}',
            ),
        ]

        array.status = [status]
        self._diagnostic_publisher.publish(array)


def main(args=None) -> None:
    rclpy.init(args=args)

    node = FallStateDetectorNode()

    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
