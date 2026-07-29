#!/usr/bin/env python3

"""
F/T-independent planar standing-balance controller for ASIMOV v1.

Mandatory inputs
----------------
/humanoid/reference/standing
    humanoid_control_msgs/msg/StandingReferenceState

/humanoid/state/dynamic_stability
    humanoid_control_msgs/msg/StabilityState

Output
------
/humanoid/control/standing_balance
    humanoid_control_msgs/msg/StandingBalanceCommand

The output is a bounded desired planar COM acceleration. It is not a joint,
actuator, CAN, ENCOS, or ros2_control command.

The node does not subscribe to F/T, wrench, force-z, CoP, simulator contact,
or simulator floating-base state.
"""

from __future__ import annotations

from collections import deque
import math
from typing import Deque, List, Optional, Tuple

import rclpy
from diagnostic_msgs.msg import (
    DiagnosticArray,
    DiagnosticStatus,
    KeyValue,
)
from geometry_msgs.msg import Point, Vector3
from humanoid_control_msgs.msg import (
    StabilityState,
    StandingBalanceCommand,
    StandingReferenceState,
)
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from std_srvs.srv import Trigger


def stamp_to_nanoseconds(stamp) -> int:
    """Convert a ROS timestamp message to integer nanoseconds."""

    return (
        int(stamp.sec) * 1_000_000_000
        + int(stamp.nanosec)
    )


def copy_stamp(destination, source) -> None:
    """Copy one ROS timestamp into another message field."""

    destination.sec = int(source.sec)
    destination.nanosec = int(source.nanosec)


def finite_values(values) -> bool:
    """Return True only when all supplied values are finite."""

    return all(
        math.isfinite(float(value))
        for value in values
    )


def vector_magnitude(
    x_value: float,
    y_value: float,
) -> float:
    """Return planar vector magnitude."""

    return math.hypot(
        float(x_value),
        float(y_value),
    )


def saturate_planar_vector(
    x_value: float,
    y_value: float,
    maximum_magnitude: float,
) -> Tuple[float, float, bool]:
    """Limit a planar vector while preserving its direction."""

    magnitude = vector_magnitude(
        x_value,
        y_value,
    )

    if (
        magnitude <= maximum_magnitude
        or magnitude <= 1.0e-12
    ):
        return (
            float(x_value),
            float(y_value),
            False,
        )

    scale = maximum_magnitude / magnitude

    return (
        float(x_value) * scale,
        float(y_value) * scale,
        True,
    )


class StandingBalanceController(Node):
    """Generate bounded planar COM-acceleration commands."""

    def __init__(self) -> None:
        super().__init__(
            'standing_balance_controller'
        )

        # ----------------------------------------------------------
        # ROS interfaces.
        # ----------------------------------------------------------
        self.declare_parameter(
            'standing_reference_topic',
            '/humanoid/reference/standing',
        )

        self.declare_parameter(
            'stability_topic',
            '/humanoid/state/dynamic_stability',
        )

        self.declare_parameter(
            'output_topic',
            '/humanoid/control/standing_balance',
        )

        self.declare_parameter(
            'required_frame_id',
            'pelvis_level',
        )

        # ----------------------------------------------------------
        # Timestamp and consistency configuration.
        # ----------------------------------------------------------
        self.declare_parameter(
            'stability_history_depth',
            100,
        )

        self.declare_parameter(
            'max_input_skew_sec',
            0.020,
        )

        self.declare_parameter(
            'max_source_age_sec',
            0.150,
        )

        self.declare_parameter(
            'future_tolerance_sec',
            0.010,
        )

        self.declare_parameter(
            'max_reference_state_position_error_m',
            0.005,
        )

        # ----------------------------------------------------------
        # Hold-mode controller gains.
        # ----------------------------------------------------------
        self.declare_parameter(
            'hold_kp',
            4.0,
        )

        self.declare_parameter(
            'hold_kd',
            3.0,
        )

        # ----------------------------------------------------------
        # Recentering-mode controller gains.
        # ----------------------------------------------------------
        self.declare_parameter(
            'recenter_kp',
            6.0,
        )

        self.declare_parameter(
            'recenter_kd',
            3.5,
        )

        # ----------------------------------------------------------
        # Recovery-mode controller gains.
        # ----------------------------------------------------------
        self.declare_parameter(
            'recovery_kp',
            8.0,
        )

        self.declare_parameter(
            'recovery_kd',
            4.0,
        )

        # ----------------------------------------------------------
        # Command safety limits.
        # ----------------------------------------------------------
        self.declare_parameter(
            'position_deadband_m',
            0.002,
        )

        self.declare_parameter(
            'maximum_position_error_m',
            0.450,
        )

        self.declare_parameter(
            'maximum_measured_speed_mps',
            1.000,
        )

        self.declare_parameter(
            'maximum_com_acceleration_mps2',
            0.600,
        )

        self.declare_parameter(
            'diagnostic_rate_hz',
            10.0,
        )

        self.standing_reference_topic = str(
            self.get_parameter(
                'standing_reference_topic'
            ).value
        )

        self.stability_topic = str(
            self.get_parameter(
                'stability_topic'
            ).value
        )

        self.output_topic = str(
            self.get_parameter(
                'output_topic'
            ).value
        )

        self.required_frame_id = str(
            self.get_parameter(
                'required_frame_id'
            ).value
        )

        self.stability_history_depth = int(
            self.get_parameter(
                'stability_history_depth'
            ).value
        )

        self.max_input_skew_sec = float(
            self.get_parameter(
                'max_input_skew_sec'
            ).value
        )

        self.max_source_age_sec = float(
            self.get_parameter(
                'max_source_age_sec'
            ).value
        )

        self.future_tolerance_sec = float(
            self.get_parameter(
                'future_tolerance_sec'
            ).value
        )

        self.max_reference_state_position_error_m = float(
            self.get_parameter(
                'max_reference_state_position_error_m'
            ).value
        )

        self.hold_kp = float(
            self.get_parameter(
                'hold_kp'
            ).value
        )

        self.hold_kd = float(
            self.get_parameter(
                'hold_kd'
            ).value
        )

        self.recenter_kp = float(
            self.get_parameter(
                'recenter_kp'
            ).value
        )

        self.recenter_kd = float(
            self.get_parameter(
                'recenter_kd'
            ).value
        )

        self.recovery_kp = float(
            self.get_parameter(
                'recovery_kp'
            ).value
        )

        self.recovery_kd = float(
            self.get_parameter(
                'recovery_kd'
            ).value
        )

        self.position_deadband_m = float(
            self.get_parameter(
                'position_deadband_m'
            ).value
        )

        self.maximum_position_error_m = float(
            self.get_parameter(
                'maximum_position_error_m'
            ).value
        )

        self.maximum_measured_speed_mps = float(
            self.get_parameter(
                'maximum_measured_speed_mps'
            ).value
        )

        self.maximum_com_acceleration_mps2 = float(
            self.get_parameter(
                'maximum_com_acceleration_mps2'
            ).value
        )

        self.diagnostic_rate_hz = float(
            self.get_parameter(
                'diagnostic_rate_hz'
            ).value
        )

        configuration_errors: List[str] = []

        if not self.standing_reference_topic:
            configuration_errors.append(
                'standing_reference_topic is empty'
            )

        if not self.stability_topic:
            configuration_errors.append(
                'stability_topic is empty'
            )

        if not self.output_topic:
            configuration_errors.append(
                'output_topic is empty'
            )

        if not self.required_frame_id:
            configuration_errors.append(
                'required_frame_id is empty'
            )

        if self.stability_history_depth < 2:
            configuration_errors.append(
                'stability_history_depth must be at least 2'
            )

        if self.max_input_skew_sec < 0.0:
            configuration_errors.append(
                'max_input_skew_sec cannot be negative'
            )

        if self.max_source_age_sec <= 0.0:
            configuration_errors.append(
                'max_source_age_sec must be positive'
            )

        if self.future_tolerance_sec < 0.0:
            configuration_errors.append(
                'future_tolerance_sec cannot be negative'
            )

        if self.max_reference_state_position_error_m < 0.0:
            configuration_errors.append(
                'max_reference_state_position_error_m '
                'cannot be negative'
            )

        for gain_name, gain_value in [
            ('hold_kp', self.hold_kp),
            ('hold_kd', self.hold_kd),
            ('recenter_kp', self.recenter_kp),
            ('recenter_kd', self.recenter_kd),
            ('recovery_kp', self.recovery_kp),
            ('recovery_kd', self.recovery_kd),
        ]:
            if gain_value < 0.0:
                configuration_errors.append(
                    f'{gain_name} cannot be negative'
                )

        if self.position_deadband_m < 0.0:
            configuration_errors.append(
                'position_deadband_m cannot be negative'
            )

        if self.maximum_position_error_m <= 0.0:
            configuration_errors.append(
                'maximum_position_error_m must be positive'
            )

        if self.maximum_measured_speed_mps <= 0.0:
            configuration_errors.append(
                'maximum_measured_speed_mps must be positive'
            )

        if self.maximum_com_acceleration_mps2 <= 0.0:
            configuration_errors.append(
                'maximum_com_acceleration_mps2 must be positive'
            )

        if self.diagnostic_rate_hz <= 0.0:
            configuration_errors.append(
                'diagnostic_rate_hz must be positive'
            )

        self.configuration_valid = (
            not configuration_errors
        )

        self.configuration_fault = '; '.join(
            configuration_errors
        )

        state_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=50,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        diagnostic_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.stability_subscription = (
            self.create_subscription(
                StabilityState,
                self.stability_topic,
                self.stability_callback,
                state_qos,
            )
        )

        self.reference_subscription = (
            self.create_subscription(
                StandingReferenceState,
                self.standing_reference_topic,
                self.reference_callback,
                state_qos,
            )
        )

        self.output_publisher = (
            self.create_publisher(
                StandingBalanceCommand,
                self.output_topic,
                state_qos,
            )
        )

        self.diagnostic_publisher = (
            self.create_publisher(
                DiagnosticArray,
                '/diagnostics',
                diagnostic_qos,
            )
        )

        self.reset_service = (
            self.create_service(
                Trigger,
                '~/reset',
                self.reset_callback,
            )
        )

        self.diagnostic_timer = self.create_timer(
            1.0 / self.diagnostic_rate_hz,
            self.publish_diagnostics,
        )

        self.stability_history: Deque[
            StabilityState
        ] = deque(
            maxlen=self.stability_history_depth
        )

        self.sequence = 0

        self.last_command_valid = False
        self.last_control_mode = (
            StandingBalanceCommand.MODE_DISABLED
        )
        self.last_command_magnitude_mps2 = math.nan
        self.last_status_message = (
            self.initial_status_message()
        )

        if self.configuration_valid:
            self.get_logger().info(
                'Started standing-balance controller: '
                'StandingReferenceState + StabilityState only, '
                'bounded planar COM-acceleration output, '
                'no joint/actuator command and no F/T feedback.'
            )

        else:
            self.get_logger().error(
                self.last_status_message
            )

    def initial_status_message(self) -> str:
        """Return startup status."""

        if not self.configuration_valid:
            return (
                'Configuration fault: '
                f'{self.configuration_fault}'
            )

        return (
            'Waiting for StandingReferenceState '
            'and StabilityState'
        )

    def stability_callback(
        self,
        message: StabilityState,
    ) -> None:
        """Store recent stability states for timestamp matching."""

        self.stability_history.append(message)

    def select_stability_state(
        self,
        reference_state: StandingReferenceState,
    ) -> Tuple[
        Optional[StabilityState],
        float,
    ]:
        """Select the state closest to both reference source stamps."""

        if not self.stability_history:
            return None, math.nan

        requested_com_ns = stamp_to_nanoseconds(
            reference_state.com_source_stamp
        )

        requested_support_ns = stamp_to_nanoseconds(
            reference_state.support_source_stamp
        )

        if (
            requested_com_ns <= 0
            or requested_support_ns <= 0
        ):
            return None, math.nan

        stability_state = min(
            self.stability_history,
            key=lambda candidate: max(
                abs(
                    stamp_to_nanoseconds(
                        candidate.com_source_stamp
                    )
                    - requested_com_ns
                ),
                abs(
                    stamp_to_nanoseconds(
                        candidate.support_source_stamp
                    )
                    - requested_support_ns
                ),
            ),
        )

        com_skew_sec = abs(
            stamp_to_nanoseconds(
                stability_state.com_source_stamp
            )
            - requested_com_ns
        ) * 1.0e-9

        support_skew_sec = abs(
            stamp_to_nanoseconds(
                stability_state.support_source_stamp
            )
            - requested_support_ns
        ) * 1.0e-9

        return (
            stability_state,
            max(
                com_skew_sec,
                support_skew_sec,
            ),
        )

    def invalid_message(
        self,
        reference_state: StandingReferenceState,
        stability_state: Optional[StabilityState],
        status_message: str,
        input_skew_sec: float,
        source_age_sec: float,
        frames_consistent: bool,
        synchronized_inputs: bool,
        reference_state_consistent: bool,
        double_support_valid: bool,
    ) -> StandingBalanceCommand:
        """Build a fail-closed zero command."""

        output = StandingBalanceCommand()

        output.header.stamp = (
            self.get_clock().now().to_msg()
        )

        output.header.frame_id = (
            self.required_frame_id
        )

        self.sequence += 1
        output.sequence = self.sequence

        copy_stamp(
            output.reference_stamp,
            reference_state.header.stamp,
        )

        copy_stamp(
            output.com_source_stamp,
            reference_state.com_source_stamp,
        )

        copy_stamp(
            output.support_source_stamp,
            reference_state.support_source_stamp,
        )

        if stability_state is not None:
            copy_stamp(
                output.stability_stamp,
                stability_state.header.stamp,
            )

        output.source_age_sec = float(
            source_age_sec
        )

        output.input_skew_sec = float(
            input_skew_sec
        )

        output.control_mode = (
            StandingBalanceCommand.MODE_INVALID
        )

        output.risk_level = (
            int(stability_state.risk_level)
            if stability_state is not None
            else 0
        )

        output.support_mode = int(
            reference_state.support_mode
        )

        output.left_contact = bool(
            reference_state.left_contact
        )

        output.right_contact = bool(
            reference_state.right_contact
        )

        output.double_support = bool(
            reference_state.double_support
        )

        output.current_com_projection = Point(
            x=math.nan,
            y=math.nan,
            z=0.0,
        )

        output.target_com_projection = Point(
            x=math.nan,
            y=math.nan,
            z=0.0,
        )

        output.position_error = Vector3(
            x=math.nan,
            y=math.nan,
            z=0.0,
        )

        output.measured_com_velocity = Vector3(
            x=math.nan,
            y=math.nan,
            z=0.0,
        )

        output.proportional_acceleration = Vector3()
        output.damping_acceleration = Vector3()
        output.raw_com_acceleration = Vector3()
        output.commanded_com_acceleration = Vector3()

        output.command_magnitude_mps2 = 0.0

        output.static_margin_m = (
            float(stability_state.static_margin_m)
            if stability_state is not None
            else math.nan
        )

        output.target_margin_m = float(
            reference_state.target_margin_m
        )

        output.acceleration_saturated = False
        output.deadband_active = False

        output.hold_control = False
        output.recenter_control = False
        output.recovery_control = False

        output.frames_consistent = bool(
            frames_consistent
        )

        output.synchronized_inputs = bool(
            synchronized_inputs
        )

        output.reference_state_consistent = bool(
            reference_state_consistent
        )

        output.input_valid = False

        output.double_support_valid = bool(
            double_support_valid
        )

        output.command_valid = False
        output.status_message = status_message

        return output

    def reference_callback(
        self,
        reference_state: StandingReferenceState,
    ) -> None:
        """Calculate one bounded standing-balance command."""

        (
            stability_state,
            input_skew_sec,
        ) = self.select_stability_state(
            reference_state
        )

        if stability_state is None:
            output = self.invalid_message(
                reference_state,
                None,
                'Waiting for a timestamp-matched StabilityState',
                input_skew_sec,
                math.nan,
                False,
                False,
                False,
                False,
            )

            self.publish_output(output)
            return

        frames_consistent = (
            reference_state.header.frame_id
            == stability_state.header.frame_id
            == self.required_frame_id
        )

        synchronized_inputs = (
            math.isfinite(input_skew_sec)
            and input_skew_sec
            <= self.max_input_skew_sec
        )

        position_consistency_error_m = math.hypot(
            float(
                reference_state.current_com_projection.x
            )
            - float(
                stability_state.com_projection.x
            ),
            float(
                reference_state.current_com_projection.y
            )
            - float(
                stability_state.com_projection.y
            ),
        )

        reference_state_consistent = (
            math.isfinite(
                position_consistency_error_m
            )
            and position_consistency_error_m
            <= self.max_reference_state_position_error_m
        )

        double_support_valid = bool(
            reference_state.double_support
            and reference_state.left_contact
            and reference_state.right_contact
            and stability_state.left_contact
            and stability_state.right_contact
        )

        oldest_source_ns = min(
            stamp_to_nanoseconds(
                reference_state.com_source_stamp
            ),
            stamp_to_nanoseconds(
                reference_state.support_source_stamp
            ),
        )

        source_age_sec = (
            self.get_clock().now().nanoseconds
            - oldest_source_ns
        ) * 1.0e-9

        current_x = float(
            stability_state.com_projection.x
        )

        current_y = float(
            stability_state.com_projection.y
        )

        target_x = float(
            reference_state.target_com_projection.x
        )

        target_y = float(
            reference_state.target_com_projection.y
        )

        velocity_x = float(
            stability_state.com_planar_velocity.x
        )

        velocity_y = float(
            stability_state.com_planar_velocity.y
        )

        numeric_inputs_valid = finite_values(
            [
                current_x,
                current_y,
                target_x,
                target_y,
                velocity_x,
                velocity_y,
                stability_state.static_margin_m,
                reference_state.target_margin_m,
                source_age_sec,
                input_skew_sec,
            ]
        )

        input_valid = (
            self.configuration_valid
            and reference_state.reference_valid
            and reference_state.input_valid
            and stability_state.estimate_valid
            and frames_consistent
            and synchronized_inputs
            and reference_state_consistent
            and double_support_valid
            and numeric_inputs_valid
            and source_age_sec
            <= self.max_source_age_sec
            and source_age_sec
            >= -self.future_tolerance_sec
        )

        if not input_valid:
            problems: List[str] = []

            if not self.configuration_valid:
                problems.append(
                    self.configuration_fault
                )

            if not reference_state.reference_valid:
                problems.append(
                    'StandingReferenceState is invalid'
                )

            if not stability_state.estimate_valid:
                problems.append(
                    'StabilityState is invalid'
                )

            if not frames_consistent:
                problems.append(
                    'frame mismatch'
                )

            if not synchronized_inputs:
                problems.append(
                    'input timestamp skew '
                    f'{input_skew_sec:.6f} s exceeds '
                    f'{self.max_input_skew_sec:.6f} s'
                )

            if not reference_state_consistent:
                problems.append(
                    'reference and stability COM differ by '
                    f'{position_consistency_error_m:.6f} m'
                )

            if not double_support_valid:
                problems.append(
                    'double support is not valid'
                )

            if not numeric_inputs_valid:
                problems.append(
                    'one or more inputs are non-finite'
                )

            if source_age_sec > self.max_source_age_sec:
                problems.append(
                    'source is stale: '
                    f'{source_age_sec:.6f} s'
                )

            if source_age_sec < -self.future_tolerance_sec:
                problems.append(
                    'source timestamp is in the future: '
                    f'{source_age_sec:.6f} s'
                )

            output = self.invalid_message(
                reference_state,
                stability_state,
                '; '.join(problems),
                input_skew_sec,
                source_age_sec,
                frames_consistent,
                synchronized_inputs,
                reference_state_consistent,
                double_support_valid,
            )

            self.publish_output(output)
            return

        error_x = target_x - current_x
        error_y = target_y - current_y

        position_error_m = vector_magnitude(
            error_x,
            error_y,
        )

        measured_speed_mps = vector_magnitude(
            velocity_x,
            velocity_y,
        )

        if (
            position_error_m
            > self.maximum_position_error_m
        ):
            output = self.invalid_message(
                reference_state,
                stability_state,
                'Position error exceeds safety limit: '
                f'{position_error_m:.6f} m > '
                f'{self.maximum_position_error_m:.6f} m',
                input_skew_sec,
                source_age_sec,
                frames_consistent,
                synchronized_inputs,
                reference_state_consistent,
                double_support_valid,
            )

            self.publish_output(output)
            return

        if (
            measured_speed_mps
            > self.maximum_measured_speed_mps
        ):
            output = self.invalid_message(
                reference_state,
                stability_state,
                'Measured COM speed exceeds safety limit: '
                f'{measured_speed_mps:.6f} m/s > '
                f'{self.maximum_measured_speed_mps:.6f} m/s',
                input_skew_sec,
                source_age_sec,
                frames_consistent,
                synchronized_inputs,
                reference_state_consistent,
                double_support_valid,
            )

            self.publish_output(output)
            return

        if reference_state.hold_reference:
            control_mode = (
                StandingBalanceCommand.MODE_HOLD
            )

            proportional_gain = self.hold_kp
            damping_gain = self.hold_kd

            hold_control = True
            recenter_control = False
            recovery_control = False
            classification = 'HOLD'

        elif reference_state.recenter_reference:
            control_mode = (
                StandingBalanceCommand.MODE_RECENTER
            )

            proportional_gain = self.recenter_kp
            damping_gain = self.recenter_kd

            hold_control = False
            recenter_control = True
            recovery_control = False
            classification = 'RECENTER'

        elif reference_state.recovery_reference:
            control_mode = (
                StandingBalanceCommand.MODE_RECOVERY
            )

            proportional_gain = self.recovery_kp
            damping_gain = self.recovery_kd

            hold_control = False
            recenter_control = False
            recovery_control = True
            classification = 'RECOVERY'

        else:
            output = self.invalid_message(
                reference_state,
                stability_state,
                'StandingReferenceState has no valid mode flag',
                input_skew_sec,
                source_age_sec,
                frames_consistent,
                synchronized_inputs,
                reference_state_consistent,
                double_support_valid,
            )

            self.publish_output(output)
            return

        deadband_active = bool(
            position_error_m
            <= self.position_deadband_m
        )

        if deadband_active:
            controlled_error_x = 0.0
            controlled_error_y = 0.0
        else:
            controlled_error_x = error_x
            controlled_error_y = error_y

        proportional_x = (
            proportional_gain
            * controlled_error_x
        )

        proportional_y = (
            proportional_gain
            * controlled_error_y
        )

        damping_x = (
            -damping_gain
            * velocity_x
        )

        damping_y = (
            -damping_gain
            * velocity_y
        )

        raw_acceleration_x = (
            proportional_x
            + damping_x
        )

        raw_acceleration_y = (
            proportional_y
            + damping_y
        )

        (
            command_x,
            command_y,
            acceleration_saturated,
        ) = saturate_planar_vector(
            raw_acceleration_x,
            raw_acceleration_y,
            self.maximum_com_acceleration_mps2,
        )

        command_magnitude_mps2 = vector_magnitude(
            command_x,
            command_y,
        )

        output = StandingBalanceCommand()

        output.header.stamp = (
            self.get_clock().now().to_msg()
        )

        output.header.frame_id = (
            self.required_frame_id
        )

        self.sequence += 1
        output.sequence = self.sequence

        copy_stamp(
            output.reference_stamp,
            reference_state.header.stamp,
        )

        copy_stamp(
            output.stability_stamp,
            stability_state.header.stamp,
        )

        copy_stamp(
            output.com_source_stamp,
            reference_state.com_source_stamp,
        )

        copy_stamp(
            output.support_source_stamp,
            reference_state.support_source_stamp,
        )

        output.source_age_sec = float(
            source_age_sec
        )

        output.input_skew_sec = float(
            input_skew_sec
        )

        output.control_mode = int(
            control_mode
        )

        output.risk_level = int(
            stability_state.risk_level
        )

        output.support_mode = int(
            stability_state.support_mode
        )

        output.left_contact = bool(
            stability_state.left_contact
        )

        output.right_contact = bool(
            stability_state.right_contact
        )

        output.double_support = True

        output.current_com_projection = Point(
            x=current_x,
            y=current_y,
            z=0.0,
        )

        output.target_com_projection = Point(
            x=target_x,
            y=target_y,
            z=0.0,
        )

        output.position_error = Vector3(
            x=error_x,
            y=error_y,
            z=0.0,
        )

        output.measured_com_velocity = Vector3(
            x=velocity_x,
            y=velocity_y,
            z=0.0,
        )

        output.proportional_acceleration = Vector3(
            x=proportional_x,
            y=proportional_y,
            z=0.0,
        )

        output.damping_acceleration = Vector3(
            x=damping_x,
            y=damping_y,
            z=0.0,
        )

        output.raw_com_acceleration = Vector3(
            x=raw_acceleration_x,
            y=raw_acceleration_y,
            z=0.0,
        )

        output.commanded_com_acceleration = Vector3(
            x=command_x,
            y=command_y,
            z=0.0,
        )

        output.command_magnitude_mps2 = float(
            command_magnitude_mps2
        )

        output.static_margin_m = float(
            stability_state.static_margin_m
        )

        output.target_margin_m = float(
            reference_state.target_margin_m
        )

        output.acceleration_saturated = bool(
            acceleration_saturated
        )

        output.deadband_active = bool(
            deadband_active
        )

        output.hold_control = bool(
            hold_control
        )

        output.recenter_control = bool(
            recenter_control
        )

        output.recovery_control = bool(
            recovery_control
        )

        output.frames_consistent = True
        output.synchronized_inputs = True
        output.reference_state_consistent = True
        output.input_valid = True
        output.double_support_valid = True
        output.command_valid = True

        output.status_message = (
            f'{classification}: '
            f'error={position_error_m:.6f} m, '
            f'speed={measured_speed_mps:.6f} m/s, '
            f'command={command_magnitude_mps2:.6f} m/s^2, '
            f'saturated={acceleration_saturated}'
        )

        self.publish_output(output)

    def publish_output(
        self,
        output: StandingBalanceCommand,
    ) -> None:
        """Publish output and update diagnostics."""

        self.output_publisher.publish(output)

        self.last_command_valid = bool(
            output.command_valid
        )

        self.last_control_mode = int(
            output.control_mode
        )

        self.last_command_magnitude_mps2 = float(
            output.command_magnitude_mps2
        )

        self.last_status_message = str(
            output.status_message
        )

    def reset_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """Clear state history and produce no stored command."""

        del request

        self.stability_history.clear()

        self.last_command_valid = False
        self.last_control_mode = (
            StandingBalanceCommand.MODE_DISABLED
        )
        self.last_command_magnitude_mps2 = math.nan
        self.last_status_message = (
            self.initial_status_message()
        )

        response.success = (
            self.configuration_valid
        )

        if response.success:
            response.message = (
                'Standing-balance controller reset; '
                'waiting for fresh inputs'
            )
        else:
            response.message = (
                self.initial_status_message()
            )

        return response

    @staticmethod
    def diagnostic_value(
        name: str,
        value,
    ) -> KeyValue:
        """Build a diagnostic key/value entry."""

        item = KeyValue()
        item.key = name
        item.value = str(value)

        return item

    def publish_diagnostics(self) -> None:
        """Publish controller health without changing its output."""

        diagnostic_array = DiagnosticArray()

        diagnostic_array.header.stamp = (
            self.get_clock().now().to_msg()
        )

        status = DiagnosticStatus()

        status.name = (
            'humanoid_control/'
            'standing_balance_controller'
        )

        status.hardware_id = 'ASIMOV_v1'

        if not self.configuration_valid:
            status.level = DiagnosticStatus.ERROR
        elif not self.last_command_valid:
            status.level = DiagnosticStatus.WARN
        elif (
            self.last_control_mode
            == StandingBalanceCommand.MODE_RECOVERY
        ):
            status.level = DiagnosticStatus.WARN
        else:
            status.level = DiagnosticStatus.OK

        status.message = self.last_status_message

        status.values = [
            self.diagnostic_value(
                'command_valid',
                self.last_command_valid,
            ),
            self.diagnostic_value(
                'control_mode',
                self.last_control_mode,
            ),
            self.diagnostic_value(
                'command_magnitude_mps2',
                self.last_command_magnitude_mps2,
            ),
            self.diagnostic_value(
                'joint_command_published',
                False,
            ),
            self.diagnostic_value(
                'actuator_command_published',
                False,
            ),
            self.diagnostic_value(
                'ft_feedback_used',
                False,
            ),
        ]

        diagnostic_array.status.append(status)

        self.diagnostic_publisher.publish(
            diagnostic_array
        )


def main(args=None) -> None:
    """Run the standing-balance controller."""

    rclpy.init(args=args)

    node = StandingBalanceController()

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
