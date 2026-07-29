#!/usr/bin/env python3

"""
Fail-closed standing-command safety gate for ASIMOV v1.

Input
-----
/humanoid/control/standing_balance
    humanoid_control_msgs/msg/StandingBalanceCommand

Output
------
/humanoid/control/standing_balance_gated
    humanoid_control_msgs/msg/GatedStandingBalanceCommand

The gate publishes only a high-level planar COM-acceleration command.
It never publishes joint, actuator, CAN, ENCOS, or ros2_control commands.

The calculation does not use F/T, wrench, force-z, CoP, simulator contact,
or simulator floating-base ground truth.
"""

from __future__ import annotations

import math
from typing import List, Tuple

import rclpy
from diagnostic_msgs.msg import (
    DiagnosticArray,
    DiagnosticStatus,
    KeyValue,
)
from geometry_msgs.msg import Vector3
from humanoid_control_msgs.msg import (
    GatedStandingBalanceCommand,
    StandingBalanceCommand,
)
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from std_srvs.srv import SetBool, Trigger


def stamp_to_nanoseconds(stamp) -> int:
    """Convert a ROS timestamp message to integer nanoseconds."""

    return (
        int(stamp.sec) * 1_000_000_000
        + int(stamp.nanosec)
    )


def copy_stamp(destination, source) -> None:
    """Copy one ROS timestamp message."""

    destination.sec = int(source.sec)
    destination.nanosec = int(source.nanosec)


def finite_values(values) -> bool:
    """Return True only when all supplied values are finite."""

    return all(
        math.isfinite(float(value))
        for value in values
    )


def planar_magnitude(
    x_value: float,
    y_value: float,
) -> float:
    """Calculate the magnitude of a planar vector."""

    return math.hypot(
        float(x_value),
        float(y_value),
    )


def saturate_planar_vector(
    x_value: float,
    y_value: float,
    maximum_magnitude: float,
) -> Tuple[float, float, bool]:
    """Limit a vector magnitude while preserving direction."""

    magnitude = planar_magnitude(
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


class StandingCommandGate(Node):
    """Apply arming, validity, mode, timeout, and slew safety gates."""

    def __init__(self) -> None:
        super().__init__(
            'standing_command_gate'
        )

        # ----------------------------------------------------------
        # ROS interfaces.
        # ----------------------------------------------------------
        self.declare_parameter(
            'input_topic',
            '/humanoid/control/standing_balance',
        )

        self.declare_parameter(
            'output_topic',
            '/humanoid/control/standing_balance_gated',
        )

        self.declare_parameter(
            'required_frame_id',
            'pelvis_level',
        )

        # ----------------------------------------------------------
        # Arming-state configuration.
        # ----------------------------------------------------------
        self.declare_parameter(
            'required_consecutive_valid_count',
            100,
        )

        self.declare_parameter(
            'maximum_consecutive_invalid_count',
            3,
        )

        # ----------------------------------------------------------
        # Source freshness and command limits.
        # ----------------------------------------------------------
        self.declare_parameter(
            'maximum_source_age_sec',
            0.150,
        )

        self.declare_parameter(
            'future_tolerance_sec',
            0.010,
        )

        self.declare_parameter(
            'input_timeout_sec',
            0.100,
        )

        self.declare_parameter(
            'maximum_input_acceleration_mps2',
            0.600,
        )

        self.declare_parameter(
            'maximum_output_acceleration_mps2',
            0.600,
        )

        self.declare_parameter(
            'maximum_acceleration_slew_mps3',
            2.000,
        )

        # ----------------------------------------------------------
        # Allowed control modes.
        #
        # Recovery is deliberately disabled at this stage because the
        # current projected COM is far outside the support polygon.
        # ----------------------------------------------------------
        self.declare_parameter(
            'allow_hold_mode',
            True,
        )

        self.declare_parameter(
            'allow_recenter_mode',
            True,
        )

        self.declare_parameter(
            'allow_recovery_mode',
            False,
        )

        self.declare_parameter(
            'diagnostic_rate_hz',
            10.0,
        )

        self.input_topic = str(
            self.get_parameter(
                'input_topic'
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

        self.required_consecutive_valid_count = int(
            self.get_parameter(
                'required_consecutive_valid_count'
            ).value
        )

        self.maximum_consecutive_invalid_count = int(
            self.get_parameter(
                'maximum_consecutive_invalid_count'
            ).value
        )

        self.maximum_source_age_sec = float(
            self.get_parameter(
                'maximum_source_age_sec'
            ).value
        )

        self.future_tolerance_sec = float(
            self.get_parameter(
                'future_tolerance_sec'
            ).value
        )

        self.input_timeout_sec = float(
            self.get_parameter(
                'input_timeout_sec'
            ).value
        )

        self.maximum_input_acceleration_mps2 = float(
            self.get_parameter(
                'maximum_input_acceleration_mps2'
            ).value
        )

        self.maximum_output_acceleration_mps2 = float(
            self.get_parameter(
                'maximum_output_acceleration_mps2'
            ).value
        )

        self.maximum_acceleration_slew_mps3 = float(
            self.get_parameter(
                'maximum_acceleration_slew_mps3'
            ).value
        )

        self.allow_hold_mode = bool(
            self.get_parameter(
                'allow_hold_mode'
            ).value
        )

        self.allow_recenter_mode = bool(
            self.get_parameter(
                'allow_recenter_mode'
            ).value
        )

        self.allow_recovery_mode = bool(
            self.get_parameter(
                'allow_recovery_mode'
            ).value
        )

        self.diagnostic_rate_hz = float(
            self.get_parameter(
                'diagnostic_rate_hz'
            ).value
        )

        configuration_errors: List[str] = []

        if not self.input_topic:
            configuration_errors.append(
                'input_topic is empty'
            )

        if not self.output_topic:
            configuration_errors.append(
                'output_topic is empty'
            )

        if not self.required_frame_id:
            configuration_errors.append(
                'required_frame_id is empty'
            )

        if self.required_consecutive_valid_count < 1:
            configuration_errors.append(
                'required_consecutive_valid_count '
                'must be at least 1'
            )

        if self.maximum_consecutive_invalid_count < 1:
            configuration_errors.append(
                'maximum_consecutive_invalid_count '
                'must be at least 1'
            )

        if self.maximum_source_age_sec <= 0.0:
            configuration_errors.append(
                'maximum_source_age_sec must be positive'
            )

        if self.future_tolerance_sec < 0.0:
            configuration_errors.append(
                'future_tolerance_sec cannot be negative'
            )

        if self.input_timeout_sec <= 0.0:
            configuration_errors.append(
                'input_timeout_sec must be positive'
            )

        if self.maximum_input_acceleration_mps2 <= 0.0:
            configuration_errors.append(
                'maximum_input_acceleration_mps2 '
                'must be positive'
            )

        if self.maximum_output_acceleration_mps2 <= 0.0:
            configuration_errors.append(
                'maximum_output_acceleration_mps2 '
                'must be positive'
            )

        if self.maximum_acceleration_slew_mps3 <= 0.0:
            configuration_errors.append(
                'maximum_acceleration_slew_mps3 '
                'must be positive'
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
            depth=100,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        diagnostic_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.input_subscription = (
            self.create_subscription(
                StandingBalanceCommand,
                self.input_topic,
                self.input_callback,
                state_qos,
            )
        )

        self.output_publisher = (
            self.create_publisher(
                GatedStandingBalanceCommand,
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

        self.arm_service = self.create_service(
            SetBool,
            '~/set_armed',
            self.set_armed_callback,
        )

        self.reset_fault_service = self.create_service(
            Trigger,
            '~/reset_fault',
            self.reset_fault_callback,
        )

        self.reset_service = self.create_service(
            Trigger,
            '~/reset',
            self.reset_callback,
        )

        self.watchdog_timer = self.create_timer(
            0.020,
            self.watchdog_callback,
        )

        self.diagnostic_timer = self.create_timer(
            1.0 / self.diagnostic_rate_hz,
            self.publish_diagnostics,
        )

        self.sequence = 0

        self.gate_state = (
            GatedStandingBalanceCommand.STATE_DISARMED
        )

        self.arm_requested = False
        self.fault_latched = False

        self.consecutive_valid_count = 0
        self.consecutive_invalid_count = 0

        self.last_input_receive_ns = None
        self.last_input_message = None

        self.last_output_x = 0.0
        self.last_output_y = 0.0
        self.last_output_time_ns = None

        self.last_command_valid = False
        self.last_status_message = (
            self.initial_status_message()
        )

        if self.configuration_valid:
            self.get_logger().info(
                'Started standing-command safety gate: '
                'default DISARMED, explicit arming required, '
                'RECOVERY disabled, zero output unless ACTIVE, '
                'no joint/actuator command and no F/T feedback.'
            )
        else:
            self.get_logger().error(
                self.last_status_message
            )

    def initial_status_message(self) -> str:
        """Return the initial fail-closed state."""

        if not self.configuration_valid:
            return (
                'Configuration fault: '
                f'{self.configuration_fault}'
            )

        return (
            'DISARMED: explicit arm request required'
        )

    def mode_is_allowed(
        self,
        message: StandingBalanceCommand,
    ) -> bool:
        """Validate the source control mode against gate policy."""

        if (
            message.control_mode
            == StandingBalanceCommand.MODE_HOLD
        ):
            return bool(
                self.allow_hold_mode
                and message.hold_control
                and not message.recenter_control
                and not message.recovery_control
            )

        if (
            message.control_mode
            == StandingBalanceCommand.MODE_RECENTER
        ):
            return bool(
                self.allow_recenter_mode
                and not message.hold_control
                and message.recenter_control
                and not message.recovery_control
            )

        if (
            message.control_mode
            == StandingBalanceCommand.MODE_RECOVERY
        ):
            return bool(
                self.allow_recovery_mode
                and not message.hold_control
                and not message.recenter_control
                and message.recovery_control
            )

        return False

    def apply_slew_limit(
        self,
        requested_x: float,
        requested_y: float,
        now_ns: int,
    ) -> Tuple[float, float, bool]:
        """Limit acceleration-vector change per second."""

        if self.last_output_time_ns is None:
            self.last_output_time_ns = now_ns

            return 0.0, 0.0, True

        elapsed_sec = max(
            0.0,
            (
                now_ns
                - self.last_output_time_ns
            ) * 1.0e-9,
        )

        maximum_change = (
            self.maximum_acceleration_slew_mps3
            * elapsed_sec
        )

        delta_x = (
            requested_x
            - self.last_output_x
        )

        delta_y = (
            requested_y
            - self.last_output_y
        )

        delta_magnitude = planar_magnitude(
            delta_x,
            delta_y,
        )

        if (
            delta_magnitude <= maximum_change
            or delta_magnitude <= 1.0e-12
        ):
            output_x = requested_x
            output_y = requested_y
            slew_limited = False
        else:
            scale = (
                maximum_change
                / delta_magnitude
            )

            output_x = (
                self.last_output_x
                + delta_x * scale
            )

            output_y = (
                self.last_output_y
                + delta_y * scale
            )

            slew_limited = True

        self.last_output_x = float(
            output_x
        )

        self.last_output_y = float(
            output_y
        )

        self.last_output_time_ns = now_ns

        return (
            output_x,
            output_y,
            slew_limited,
        )

    def reset_output_state(self) -> None:
        """Reset slew history to an exact zero output."""

        self.last_output_x = 0.0
        self.last_output_y = 0.0
        self.last_output_time_ns = (
            self.get_clock().now().nanoseconds
        )

    def input_callback(
        self,
        message: StandingBalanceCommand,
    ) -> None:
        """Validate one balance command and apply gate state."""

        now_ns = (
            self.get_clock().now().nanoseconds
        )

        self.last_input_receive_ns = now_ns
        self.last_input_message = message

        oldest_source_ns = min(
            stamp_to_nanoseconds(
                message.com_source_stamp
            ),
            stamp_to_nanoseconds(
                message.support_source_stamp
            ),
        )

        if oldest_source_ns > 0:
            source_age_sec = (
                now_ns
                - oldest_source_ns
            ) * 1.0e-9
        else:
            source_age_sec = math.nan

        requested_x = float(
            message.commanded_com_acceleration.x
        )

        requested_y = float(
            message.commanded_com_acceleration.y
        )

        calculated_magnitude = planar_magnitude(
            requested_x,
            requested_y,
        )

        frame_valid = bool(
            message.header.frame_id
            == self.required_frame_id
        )

        freshness_valid = bool(
            math.isfinite(source_age_sec)
            and source_age_sec
            <= self.maximum_source_age_sec
            and source_age_sec
            >= -self.future_tolerance_sec
        )

        finite_values_valid = finite_values(
            [
                requested_x,
                requested_y,
                calculated_magnitude,
                message.command_magnitude_mps2,
                source_age_sec,
            ]
        )

        magnitude_valid = bool(
            finite_values_valid
            and calculated_magnitude
            <= self.maximum_input_acceleration_mps2
            + 1.0e-6
            and abs(
                calculated_magnitude
                - float(
                    message.command_magnitude_mps2
                )
            )
            <= 1.0e-5
        )

        source_flags_valid = bool(
            message.command_valid
            and message.input_valid
            and message.frames_consistent
            and message.synchronized_inputs
            and message.reference_state_consistent
            and message.double_support_valid
        )

        double_support_valid = bool(
            message.double_support
            and message.left_contact
            and message.right_contact
        )

        mode_allowed = self.mode_is_allowed(
            message
        )

        input_valid = bool(
            self.configuration_valid
            and frame_valid
            and freshness_valid
            and finite_values_valid
            and magnitude_valid
            and source_flags_valid
            and double_support_valid
            and mode_allowed
        )

        reasons: List[str] = []

        if not self.configuration_valid:
            reasons.append(
                self.configuration_fault
            )

        if not frame_valid:
            reasons.append(
                'frame is invalid'
            )

        if not freshness_valid:
            reasons.append(
                'source freshness is invalid'
            )

        if not finite_values_valid:
            reasons.append(
                'one or more command values are non-finite'
            )

        if not magnitude_valid:
            reasons.append(
                'input acceleration magnitude is invalid'
            )

        if not source_flags_valid:
            reasons.append(
                'StandingBalanceCommand validation flags are false'
            )

        if not double_support_valid:
            reasons.append(
                'double support is invalid'
            )

        if not mode_allowed:
            if (
                message.control_mode
                == StandingBalanceCommand.MODE_RECOVERY
                and not self.allow_recovery_mode
            ):
                reasons.append(
                    'RECOVERY mode is disabled by safety policy'
                )
            else:
                reasons.append(
                    'source control mode is not allowed'
                )

        if self.fault_latched:
            self.gate_state = (
                GatedStandingBalanceCommand.STATE_FAULT
            )

        elif not self.arm_requested:
            self.gate_state = (
                GatedStandingBalanceCommand.STATE_DISARMED
            )

        elif (
            self.gate_state
            == GatedStandingBalanceCommand.STATE_DISARMED
        ):
            self.gate_state = (
                GatedStandingBalanceCommand.STATE_ARMING
            )

        if input_valid:
            self.consecutive_invalid_count = 0

            if (
                self.gate_state
                == GatedStandingBalanceCommand.STATE_ARMING
            ):
                self.consecutive_valid_count += 1

                if (
                    self.consecutive_valid_count
                    >= self.required_consecutive_valid_count
                ):
                    self.gate_state = (
                        GatedStandingBalanceCommand.STATE_ACTIVE
                    )

                    self.reset_output_state()

            elif (
                self.gate_state
                == GatedStandingBalanceCommand.STATE_ACTIVE
            ):
                self.consecutive_valid_count = min(
                    self.consecutive_valid_count + 1,
                    self.required_consecutive_valid_count,
                )

        else:
            self.consecutive_valid_count = 0
            self.consecutive_invalid_count += 1

            if (
                self.gate_state
                == GatedStandingBalanceCommand.STATE_ACTIVE
                and self.consecutive_invalid_count
                >= self.maximum_consecutive_invalid_count
            ):
                self.fault_latched = True
                self.arm_requested = False

                self.gate_state = (
                    GatedStandingBalanceCommand.STATE_FAULT
                )

        gate_active = bool(
            input_valid
            and self.gate_state
            == GatedStandingBalanceCommand.STATE_ACTIVE
            and self.arm_requested
            and not self.fault_latched
        )

        acceleration_saturated = False
        slew_limited = False

        if gate_active:
            (
                limited_x,
                limited_y,
                acceleration_saturated,
            ) = saturate_planar_vector(
                requested_x,
                requested_y,
                self.maximum_output_acceleration_mps2,
            )

            (
                gated_x,
                gated_y,
                slew_limited,
            ) = self.apply_slew_limit(
                limited_x,
                limited_y,
                now_ns,
            )

            command_valid = True
            output_zeroed = False

            status_message = (
                'ACTIVE: gated standing-balance '
                'command is valid'
            )

        else:
            gated_x = 0.0
            gated_y = 0.0

            self.reset_output_state()

            command_valid = False
            output_zeroed = True

            if self.fault_latched:
                status_message = (
                    'FAULT: output forced to zero; '
                    'reset_fault is required'
                )

            elif not self.arm_requested:
                status_message = (
                    'DISARMED: output forced to zero'
                )

            elif (
                self.gate_state
                == GatedStandingBalanceCommand.STATE_ARMING
            ):
                if input_valid:
                    status_message = (
                        'ARMING: valid sample '
                        f'{self.consecutive_valid_count}/'
                        f'{self.required_consecutive_valid_count}; '
                        'output forced to zero'
                    )
                else:
                    status_message = (
                        'ARMING: '
                        + '; '.join(reasons)
                        + '; output forced to zero'
                    )

            else:
                status_message = (
                    '; '.join(reasons)
                    + '; output forced to zero'
                )

        output = self.build_output(
            message=message,
            source_age_sec=source_age_sec,
            frame_valid=frame_valid,
            freshness_valid=freshness_valid,
            finite_values_valid=finite_values_valid,
            magnitude_valid=magnitude_valid,
            source_flags_valid=source_flags_valid,
            mode_allowed=mode_allowed,
            double_support_valid=double_support_valid,
            requested_x=requested_x,
            requested_y=requested_y,
            requested_magnitude=calculated_magnitude,
            gated_x=gated_x,
            gated_y=gated_y,
            gate_active=gate_active,
            output_zeroed=output_zeroed,
            acceleration_saturated=acceleration_saturated,
            slew_limited=slew_limited,
            command_valid=command_valid,
            status_message=status_message,
        )

        self.publish_output(output)

    def build_output(
        self,
        *,
        message: StandingBalanceCommand,
        source_age_sec: float,
        frame_valid: bool,
        freshness_valid: bool,
        finite_values_valid: bool,
        magnitude_valid: bool,
        source_flags_valid: bool,
        mode_allowed: bool,
        double_support_valid: bool,
        requested_x: float,
        requested_y: float,
        requested_magnitude: float,
        gated_x: float,
        gated_y: float,
        gate_active: bool,
        output_zeroed: bool,
        acceleration_saturated: bool,
        slew_limited: bool,
        command_valid: bool,
        status_message: str,
    ) -> GatedStandingBalanceCommand:
        """Construct one complete gate output message."""

        output = GatedStandingBalanceCommand()

        output.header.stamp = (
            self.get_clock().now().to_msg()
        )

        output.header.frame_id = (
            self.required_frame_id
        )

        self.sequence += 1
        output.sequence = self.sequence

        copy_stamp(
            output.input_stamp,
            message.header.stamp,
        )

        copy_stamp(
            output.com_source_stamp,
            message.com_source_stamp,
        )

        copy_stamp(
            output.support_source_stamp,
            message.support_source_stamp,
        )

        output.source_age_sec = float(
            source_age_sec
        )

        output.gate_state = int(
            self.gate_state
        )

        output.arm_requested = bool(
            self.arm_requested
        )

        output.fault_latched = bool(
            self.fault_latched
        )

        output.consecutive_valid_count = int(
            self.consecutive_valid_count
        )

        output.consecutive_invalid_count = int(
            self.consecutive_invalid_count
        )

        output.required_consecutive_valid_count = int(
            self.required_consecutive_valid_count
        )

        output.maximum_consecutive_invalid_count = int(
            self.maximum_consecutive_invalid_count
        )

        output.source_control_mode = int(
            message.control_mode
        )

        output.source_risk_level = int(
            message.risk_level
        )

        output.source_support_mode = int(
            message.support_mode
        )

        output.left_contact = bool(
            message.left_contact
        )

        output.right_contact = bool(
            message.right_contact
        )

        output.double_support = bool(
            message.double_support
        )

        output.requested_com_acceleration = Vector3(
            x=float(requested_x),
            y=float(requested_y),
            z=0.0,
        )

        output.requested_magnitude_mps2 = float(
            requested_magnitude
        )

        output.gated_com_acceleration = Vector3(
            x=float(gated_x),
            y=float(gated_y),
            z=0.0,
        )

        output.gated_magnitude_mps2 = float(
            planar_magnitude(
                gated_x,
                gated_y,
            )
        )

        output.frame_valid = bool(
            frame_valid
        )

        output.freshness_valid = bool(
            freshness_valid
        )

        output.finite_values_valid = bool(
            finite_values_valid
        )

        output.magnitude_valid = bool(
            magnitude_valid
        )

        output.source_flags_valid = bool(
            source_flags_valid
        )

        output.mode_allowed = bool(
            mode_allowed
        )

        output.double_support_valid = bool(
            double_support_valid
        )

        output.gate_active = bool(
            gate_active
        )

        output.output_zeroed = bool(
            output_zeroed
        )

        output.acceleration_saturated = bool(
            acceleration_saturated
        )

        output.slew_limited = bool(
            slew_limited
        )

        output.command_valid = bool(
            command_valid
        )

        output.status_message = status_message

        return output

    def publish_output(
        self,
        output: GatedStandingBalanceCommand,
    ) -> None:
        """Publish one gated command and update diagnostics."""

        self.output_publisher.publish(output)

        self.last_command_valid = bool(
            output.command_valid
        )

        self.last_status_message = str(
            output.status_message
        )

    def publish_zero_without_input(
        self,
        status_message: str,
    ) -> None:
        """Publish a zero gate state when no source message is available."""

        output = GatedStandingBalanceCommand()

        output.header.stamp = (
            self.get_clock().now().to_msg()
        )

        output.header.frame_id = (
            self.required_frame_id
        )

        self.sequence += 1
        output.sequence = self.sequence

        output.source_age_sec = math.nan

        output.gate_state = int(
            self.gate_state
        )

        output.arm_requested = bool(
            self.arm_requested
        )

        output.fault_latched = bool(
            self.fault_latched
        )

        output.consecutive_valid_count = int(
            self.consecutive_valid_count
        )

        output.consecutive_invalid_count = int(
            self.consecutive_invalid_count
        )

        output.required_consecutive_valid_count = int(
            self.required_consecutive_valid_count
        )

        output.maximum_consecutive_invalid_count = int(
            self.maximum_consecutive_invalid_count
        )

        output.gated_com_acceleration = Vector3()
        output.gated_magnitude_mps2 = 0.0

        output.gate_active = False
        output.output_zeroed = True
        output.command_valid = False
        output.status_message = status_message

        self.publish_output(output)

    def watchdog_callback(self) -> None:
        """Force zero and fault ACTIVE mode after an input timeout."""

        if self.last_input_receive_ns is None:
            return

        if (
            self.gate_state
            not in (
                GatedStandingBalanceCommand.STATE_ARMING,
                GatedStandingBalanceCommand.STATE_ACTIVE,
            )
        ):
            return

        now_ns = (
            self.get_clock().now().nanoseconds
        )

        elapsed_sec = (
            now_ns
            - self.last_input_receive_ns
        ) * 1.0e-9

        if elapsed_sec <= self.input_timeout_sec:
            return

        self.consecutive_valid_count = 0

        if (
            self.gate_state
            == GatedStandingBalanceCommand.STATE_ACTIVE
        ):
            self.fault_latched = True
            self.arm_requested = False

            self.gate_state = (
                GatedStandingBalanceCommand.STATE_FAULT
            )

            status_message = (
                'FAULT: StandingBalanceCommand timeout '
                f'after {elapsed_sec:.6f} s; '
                'output forced to zero'
            )
        else:
            status_message = (
                'ARMING: waiting for fresh '
                'StandingBalanceCommand; '
                'output forced to zero'
            )

        self.reset_output_state()
        self.publish_zero_without_input(
            status_message
        )

        self.last_input_receive_ns = now_ns

    def set_armed_callback(
        self,
        request: SetBool.Request,
        response: SetBool.Response,
    ) -> SetBool.Response:
        """Request arming or immediately disarm the gate."""

        if request.data:
            if not self.configuration_valid:
                response.success = False
                response.message = (
                    'Cannot arm: '
                    f'{self.configuration_fault}'
                )

                return response

            if self.fault_latched:
                response.success = False
                response.message = (
                    'Cannot arm: fault is latched; '
                    'call reset_fault first'
                )

                return response

            self.arm_requested = True

            self.gate_state = (
                GatedStandingBalanceCommand.STATE_ARMING
            )

            self.consecutive_valid_count = 0
            self.consecutive_invalid_count = 0

            self.reset_output_state()

            response.success = True
            response.message = (
                'Arm requested; gate entered ARMING'
            )

            self.publish_zero_without_input(
                'ARMING: waiting for consecutive '
                'valid allowed-mode commands; '
                'output forced to zero'
            )

            return response

        self.arm_requested = False

        self.gate_state = (
            GatedStandingBalanceCommand.STATE_DISARMED
        )

        self.consecutive_valid_count = 0
        self.consecutive_invalid_count = 0

        self.reset_output_state()

        response.success = True
        response.message = (
            'Gate disarmed; output forced to zero'
        )

        self.publish_zero_without_input(
            'DISARMED: output forced to zero'
        )

        return response

    def reset_fault_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """Clear a latched fault and return to DISARMED."""

        del request

        self.fault_latched = False
        self.arm_requested = False

        self.gate_state = (
            GatedStandingBalanceCommand.STATE_DISARMED
        )

        self.consecutive_valid_count = 0
        self.consecutive_invalid_count = 0

        self.reset_output_state()

        response.success = (
            self.configuration_valid
        )

        response.message = (
            'Fault cleared; gate is DISARMED'
            if response.success
            else self.initial_status_message()
        )

        self.publish_zero_without_input(
            'DISARMED: fault cleared; '
            'explicit arm request required'
        )

        return response

    def reset_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """Reset all runtime state and return to DISARMED."""

        del request

        self.fault_latched = False
        self.arm_requested = False

        self.gate_state = (
            GatedStandingBalanceCommand.STATE_DISARMED
        )

        self.consecutive_valid_count = 0
        self.consecutive_invalid_count = 0

        self.last_input_receive_ns = None
        self.last_input_message = None

        self.reset_output_state()

        response.success = (
            self.configuration_valid
        )

        response.message = (
            'Standing-command gate reset; '
            'gate is DISARMED'
            if response.success
            else self.initial_status_message()
        )

        self.publish_zero_without_input(
            self.initial_status_message()
        )

        return response

    @staticmethod
    def diagnostic_value(
        name: str,
        value,
    ) -> KeyValue:
        """Build one diagnostic key/value entry."""

        item = KeyValue()
        item.key = name
        item.value = str(value)

        return item

    def publish_diagnostics(self) -> None:
        """Publish gate state without affecting command output."""

        diagnostic_array = DiagnosticArray()

        diagnostic_array.header.stamp = (
            self.get_clock().now().to_msg()
        )

        status = DiagnosticStatus()

        status.name = (
            'humanoid_control/'
            'standing_command_gate'
        )

        status.hardware_id = 'ASIMOV_v1'

        if not self.configuration_valid:
            status.level = DiagnosticStatus.ERROR
        elif self.fault_latched:
            status.level = DiagnosticStatus.ERROR
        elif (
            self.gate_state
            == GatedStandingBalanceCommand.STATE_ACTIVE
        ):
            status.level = DiagnosticStatus.OK
        else:
            status.level = DiagnosticStatus.WARN

        status.message = self.last_status_message

        status.values = [
            self.diagnostic_value(
                'gate_state',
                self.gate_state,
            ),
            self.diagnostic_value(
                'arm_requested',
                self.arm_requested,
            ),
            self.diagnostic_value(
                'fault_latched',
                self.fault_latched,
            ),
            self.diagnostic_value(
                'consecutive_valid_count',
                self.consecutive_valid_count,
            ),
            self.diagnostic_value(
                'consecutive_invalid_count',
                self.consecutive_invalid_count,
            ),
            self.diagnostic_value(
                'command_valid',
                self.last_command_valid,
            ),
            self.diagnostic_value(
                'allow_recovery_mode',
                self.allow_recovery_mode,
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
    """Run the standing-command gate."""

    rclpy.init(args=args)

    node = StandingCommandGate()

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
