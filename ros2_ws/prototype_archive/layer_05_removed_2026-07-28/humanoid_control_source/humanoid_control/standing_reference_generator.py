#!/usr/bin/env python3

"""
F/T-independent standing-reference generator for ASIMOV v1.

Mandatory inputs
----------------
/humanoid/state/dynamic_stability
    humanoid_control_msgs/msg/StabilityState

/humanoid/state/support_polygon
    humanoid_control_msgs/msg/SupportPolygonState

Output
------
/humanoid/reference/standing
    humanoid_control_msgs/msg/StandingReferenceState

The node does not publish actuator commands. It selects a safe planar COM
reference for a later standing controller.

No F/T, wrench, force-z, CoP, simulator-contact, or simulator floating-base
state is used.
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
from humanoid_control.dynamic_stability_estimator import (
    copy_stamp,
    normalized_polygon,
    polygon_is_convex,
    signed_margin_to_polygon,
    stamp_to_nanoseconds,
)
from humanoid_control_msgs.msg import (
    StabilityState,
    StandingReferenceState,
    SupportPolygonState,
)
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from std_srvs.srv import Trigger


Point2 = Tuple[float, float]


def finite_values(values) -> bool:
    """Return True only when every supplied value is finite."""

    return all(
        math.isfinite(float(value))
        for value in values
    )


class StandingReferenceGenerator(Node):
    """Generate a safe planar COM reference for standing."""

    def __init__(self) -> None:
        super().__init__(
            'standing_reference_generator'
        )

        # ----------------------------------------------------------
        # ROS interfaces.
        # ----------------------------------------------------------
        self.declare_parameter(
            'stability_topic',
            '/humanoid/state/dynamic_stability',
        )

        self.declare_parameter(
            'support_polygon_topic',
            '/humanoid/state/support_polygon',
        )

        self.declare_parameter(
            'output_topic',
            '/humanoid/reference/standing',
        )

        self.declare_parameter(
            'required_frame_id',
            'pelvis_level',
        )

        # ----------------------------------------------------------
        # Timestamp and history configuration.
        # ----------------------------------------------------------
        self.declare_parameter(
            'support_history_depth',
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

        # ----------------------------------------------------------
        # Standing-reference policy.
        # ----------------------------------------------------------
        self.declare_parameter(
            'hold_margin_m',
            0.040,
        )

        self.declare_parameter(
            'minimum_target_margin_m',
            0.005,
        )

        self.declare_parameter(
            'diagnostic_rate_hz',
            10.0,
        )

        self.stability_topic = str(
            self.get_parameter(
                'stability_topic'
            ).value
        )

        self.support_polygon_topic = str(
            self.get_parameter(
                'support_polygon_topic'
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

        self.support_history_depth = int(
            self.get_parameter(
                'support_history_depth'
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

        self.hold_margin_m = float(
            self.get_parameter(
                'hold_margin_m'
            ).value
        )

        self.minimum_target_margin_m = float(
            self.get_parameter(
                'minimum_target_margin_m'
            ).value
        )

        self.diagnostic_rate_hz = float(
            self.get_parameter(
                'diagnostic_rate_hz'
            ).value
        )

        configuration_errors: List[str] = []

        if not self.stability_topic:
            configuration_errors.append(
                'stability_topic is empty'
            )

        if not self.support_polygon_topic:
            configuration_errors.append(
                'support_polygon_topic is empty'
            )

        if not self.output_topic:
            configuration_errors.append(
                'output_topic is empty'
            )

        if not self.required_frame_id:
            configuration_errors.append(
                'required_frame_id is empty'
            )

        if self.support_history_depth < 2:
            configuration_errors.append(
                'support_history_depth must be at least 2'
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

        if self.hold_margin_m < 0.0:
            configuration_errors.append(
                'hold_margin_m cannot be negative'
            )

        if self.minimum_target_margin_m < 0.0:
            configuration_errors.append(
                'minimum_target_margin_m cannot be negative'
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

        self.support_subscription = (
            self.create_subscription(
                SupportPolygonState,
                self.support_polygon_topic,
                self.support_callback,
                state_qos,
            )
        )

        self.stability_subscription = (
            self.create_subscription(
                StabilityState,
                self.stability_topic,
                self.stability_callback,
                state_qos,
            )
        )

        self.output_publisher = (
            self.create_publisher(
                StandingReferenceState,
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

        # Keep recent polygons so each StabilityState can be matched to
        # the exact or nearest support_source_stamp.
        self.support_history: Deque[
            SupportPolygonState
        ] = deque(
            maxlen=self.support_history_depth
        )

        self.sequence = 0
        self.last_reference_valid = False
        self.last_reference_mode = (
            StandingReferenceState.MODE_UNKNOWN
        )
        self.last_current_margin_m = math.nan
        self.last_target_margin_m = math.nan
        self.last_status_message = (
            self.initial_status_message()
        )

        if self.configuration_valid:
            self.get_logger().info(
                'Started standing-reference generator: '
                'StabilityState + SupportPolygonState only, '
                'hold/recenter/recovery planar COM reference, '
                'no actuator command and no F/T feedback.'
            )
        else:
            self.get_logger().error(
                self.last_status_message
            )

    def initial_status_message(self) -> str:
        """Return the initial node status."""

        if not self.configuration_valid:
            return (
                'Configuration fault: '
                f'{self.configuration_fault}'
            )

        return (
            'Waiting for StabilityState '
            'and SupportPolygonState'
        )

    def support_callback(
        self,
        message: SupportPolygonState,
    ) -> None:
        """Store recent support-polygon states."""

        self.support_history.append(message)

    def select_support_state(
        self,
        stability_state: StabilityState,
    ) -> Tuple[
        Optional[SupportPolygonState],
        float,
    ]:
        """Return the polygon closest to support_source_stamp."""

        if not self.support_history:
            return None, math.nan

        requested_stamp_ns = stamp_to_nanoseconds(
            stability_state.support_source_stamp
        )

        if requested_stamp_ns <= 0:
            return None, math.nan

        support_state = min(
            self.support_history,
            key=lambda candidate: abs(
                stamp_to_nanoseconds(
                    candidate.source_stamp
                )
                - requested_stamp_ns
            ),
        )

        support_stamp_ns = stamp_to_nanoseconds(
            support_state.source_stamp
        )

        input_skew_sec = abs(
            support_stamp_ns
            - requested_stamp_ns
        ) * 1.0e-9

        return support_state, input_skew_sec

    def invalid_message(
        self,
        stability_state: StabilityState,
        support_state: Optional[
            SupportPolygonState
        ],
        status_message: str,
        input_skew_sec: float,
        source_age_sec: float,
        frames_consistent: bool,
        synchronized_inputs: bool,
        polygon_convex: bool,
    ) -> StandingReferenceState:
        """Construct a fail-closed invalid reference."""

        output = StandingReferenceState()

        output.header.stamp = (
            self.get_clock().now().to_msg()
        )

        output.header.frame_id = (
            self.required_frame_id
        )

        self.sequence += 1
        output.sequence = self.sequence

        copy_stamp(
            output.stability_stamp,
            stability_state.header.stamp,
        )

        copy_stamp(
            output.com_source_stamp,
            stability_state.com_source_stamp,
        )

        copy_stamp(
            output.support_source_stamp,
            stability_state.support_source_stamp,
        )

        output.source_age_sec = float(
            source_age_sec
        )

        output.input_skew_sec = float(
            input_skew_sec
        )

        output.reference_mode = (
            StandingReferenceState.MODE_INVALID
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

        output.double_support = bool(
            stability_state.left_contact
            and stability_state.right_contact
        )

        output.current_com_projection = Point(
            x=math.nan,
            y=math.nan,
            z=0.0,
        )

        output.support_centroid = Point(
            x=math.nan,
            y=math.nan,
            z=0.0,
        )

        output.target_com_projection = Point(
            x=math.nan,
            y=math.nan,
            z=0.0,
        )

        output.reference_error = Vector3(
            x=math.nan,
            y=math.nan,
            z=0.0,
        )

        output.current_margin_m = math.nan
        output.target_margin_m = math.nan
        output.target_distance_m = math.nan

        output.hold_reference = False
        output.recenter_reference = False
        output.recovery_reference = False

        output.frames_consistent = bool(
            frames_consistent
        )

        output.synchronized_inputs = bool(
            synchronized_inputs
        )

        output.polygon_convex = bool(
            polygon_convex
        )

        output.input_valid = False
        output.target_inside_support = False
        output.reference_valid = False
        output.status_message = status_message

        if support_state is not None:
            output.support_centroid = Point(
                x=float(
                    support_state.centroid.x
                ),
                y=float(
                    support_state.centroid.y
                ),
                z=0.0,
            )

        return output

    def stability_callback(
        self,
        stability_state: StabilityState,
    ) -> None:
        """Generate a standing reference from stability and support."""

        support_state, input_skew_sec = (
            self.select_support_state(
                stability_state
            )
        )

        if support_state is None:
            output = self.invalid_message(
                stability_state,
                None,
                'Waiting for a timestamp-matched '
                'SupportPolygonState',
                input_skew_sec,
                math.nan,
                False,
                False,
                False,
            )

            self.publish_output(output)
            return

        frames_consistent = (
            stability_state.header.frame_id
            == support_state.header.frame_id
            == self.required_frame_id
        )

        synchronized_inputs = (
            math.isfinite(input_skew_sec)
            and input_skew_sec
            <= self.max_input_skew_sec
        )

        oldest_source_ns = min(
            stamp_to_nanoseconds(
                stability_state.com_source_stamp
            ),
            stamp_to_nanoseconds(
                support_state.source_stamp
            ),
        )

        source_age_sec = (
            self.get_clock().now().nanoseconds
            - oldest_source_ns
        ) * 1.0e-9

        polygon = normalized_polygon(
            [
                (
                    point.x,
                    point.y,
                )
                for point
                in support_state.support_polygon.points
            ]
        )

        polygon_convex = polygon_is_convex(
            polygon
        )

        input_valid = (
            self.configuration_valid
            and stability_state.estimate_valid
            and support_state.estimate_valid
            and support_state.polygon_valid
            and frames_consistent
            and synchronized_inputs
            and polygon_convex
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

            if not stability_state.estimate_valid:
                problems.append(
                    'StabilityState is invalid'
                )

            if (
                not support_state.estimate_valid
                or not support_state.polygon_valid
            ):
                problems.append(
                    'SupportPolygonState is invalid'
                )

            if not frames_consistent:
                problems.append(
                    'frame mismatch'
                )

            if not synchronized_inputs:
                problems.append(
                    'support timestamp skew '
                    f'{input_skew_sec:.6f} s exceeds '
                    f'{self.max_input_skew_sec:.6f} s'
                )

            if not polygon_convex:
                problems.append(
                    'support polygon is non-convex'
                )

            if source_age_sec > self.max_source_age_sec:
                problems.append(
                    'source is stale: '
                    f'{source_age_sec:.6f} s'
                )

            if (
                source_age_sec
                < -self.future_tolerance_sec
            ):
                problems.append(
                    'source timestamp is in the future: '
                    f'{source_age_sec:.6f} s'
                )

            output = self.invalid_message(
                stability_state,
                support_state,
                '; '.join(problems),
                input_skew_sec,
                source_age_sec,
                frames_consistent,
                synchronized_inputs,
                polygon_convex,
            )

            self.publish_output(output)
            return

        current_point: Point2 = (
            float(
                stability_state.com_projection.x
            ),
            float(
                stability_state.com_projection.y
            ),
        )

        centroid_point: Point2 = (
            float(
                support_state.centroid.x
            ),
            float(
                support_state.centroid.y
            ),
        )

        if not finite_values(
            [
                current_point[0],
                current_point[1],
                centroid_point[0],
                centroid_point[1],
                stability_state.static_margin_m,
            ]
        ):
            output = self.invalid_message(
                stability_state,
                support_state,
                'Current COM, centroid, or margin '
                'contains a non-finite value',
                input_skew_sec,
                source_age_sec,
                frames_consistent,
                synchronized_inputs,
                polygon_convex,
            )

            self.publish_output(output)
            return

        # ----------------------------------------------------------
        # Select the raw planar standing reference.
        # ----------------------------------------------------------
        if (
            stability_state.stable
            and stability_state.static_margin_m
            >= self.hold_margin_m
        ):
            reference_mode = (
                StandingReferenceState.MODE_HOLD
            )

            target_point = current_point
            hold_reference = True
            recenter_reference = False
            recovery_reference = False
            classification = 'HOLD'

        elif (
            stability_state.warning
            or stability_state.stable
        ):
            reference_mode = (
                StandingReferenceState.MODE_RECENTER
            )

            target_point = centroid_point
            hold_reference = False
            recenter_reference = True
            recovery_reference = False
            classification = 'RECENTER'

        elif stability_state.unstable:
            reference_mode = (
                StandingReferenceState.MODE_RECOVERY
            )

            target_point = centroid_point
            hold_reference = False
            recenter_reference = False
            recovery_reference = True
            classification = 'RECOVERY'

        else:
            output = self.invalid_message(
                stability_state,
                support_state,
                'StabilityState has no valid '
                'classification flag',
                input_skew_sec,
                source_age_sec,
                frames_consistent,
                synchronized_inputs,
                polygon_convex,
            )

            self.publish_output(output)
            return

        (
            target_margin_m,
            _,
            _,
            target_inside_support,
        ) = signed_margin_to_polygon(
            target_point,
            polygon,
        )

        target_distance_m = math.hypot(
            target_point[0]
            - current_point[0],
            target_point[1]
            - current_point[1],
        )

        reference_valid = (
            math.isfinite(target_margin_m)
            and target_inside_support
            and target_margin_m
            >= self.minimum_target_margin_m
        )

        output = StandingReferenceState()

        output.header.stamp = (
            self.get_clock().now().to_msg()
        )

        output.header.frame_id = (
            self.required_frame_id
        )

        self.sequence += 1
        output.sequence = self.sequence

        copy_stamp(
            output.stability_stamp,
            stability_state.header.stamp,
        )

        copy_stamp(
            output.com_source_stamp,
            stability_state.com_source_stamp,
        )

        copy_stamp(
            output.support_source_stamp,
            support_state.source_stamp,
        )

        output.source_age_sec = float(
            source_age_sec
        )

        output.input_skew_sec = float(
            input_skew_sec
        )

        output.reference_mode = int(
            reference_mode
        )

        output.support_mode = int(
            support_state.support_mode
        )

        output.left_contact = bool(
            support_state.left_contact
        )

        output.right_contact = bool(
            support_state.right_contact
        )

        output.double_support = bool(
            support_state.left_contact
            and support_state.right_contact
        )

        output.current_com_projection = Point(
            x=current_point[0],
            y=current_point[1],
            z=0.0,
        )

        output.support_centroid = Point(
            x=centroid_point[0],
            y=centroid_point[1],
            z=0.0,
        )

        output.target_com_projection = Point(
            x=target_point[0],
            y=target_point[1],
            z=0.0,
        )

        output.reference_error = Vector3(
            x=target_point[0]
            - current_point[0],
            y=target_point[1]
            - current_point[1],
            z=0.0,
        )

        output.current_margin_m = float(
            stability_state.static_margin_m
        )

        output.target_margin_m = float(
            target_margin_m
        )

        output.target_distance_m = float(
            target_distance_m
        )

        output.hold_reference = bool(
            hold_reference
        )

        output.recenter_reference = bool(
            recenter_reference
        )

        output.recovery_reference = bool(
            recovery_reference
        )

        output.frames_consistent = True
        output.synchronized_inputs = True
        output.polygon_convex = True
        output.input_valid = True

        output.target_inside_support = bool(
            target_inside_support
        )

        output.reference_valid = bool(
            reference_valid
        )

        if reference_valid:
            output.status_message = (
                f'{classification}: '
                f'current_margin='
                f'{stability_state.static_margin_m:.6f} m, '
                f'target_margin='
                f'{target_margin_m:.6f} m, '
                f'target_distance='
                f'{target_distance_m:.6f} m'
            )
        else:
            output.status_message = (
                f'{classification} target rejected: '
                f'target_inside='
                f'{target_inside_support}, '
                f'target_margin='
                f'{target_margin_m:.6f} m, '
                f'required_margin='
                f'{self.minimum_target_margin_m:.6f} m'
            )

        self.publish_output(output)

    def publish_output(
        self,
        output: StandingReferenceState,
    ) -> None:
        """Publish and store concise diagnostic state."""

        self.output_publisher.publish(output)

        self.last_reference_valid = bool(
            output.reference_valid
        )

        self.last_reference_mode = int(
            output.reference_mode
        )

        self.last_current_margin_m = float(
            output.current_margin_m
        )

        self.last_target_margin_m = float(
            output.target_margin_m
        )

        self.last_status_message = str(
            output.status_message
        )

    def reset_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """Clear cached support-polygon history."""

        del request

        self.support_history.clear()

        self.last_reference_valid = False
        self.last_reference_mode = (
            StandingReferenceState.MODE_UNKNOWN
        )
        self.last_current_margin_m = math.nan
        self.last_target_margin_m = math.nan

        self.last_status_message = (
            self.initial_status_message()
        )

        response.success = (
            self.configuration_valid
        )

        if response.success:
            response.message = (
                'Standing-reference generator reset; '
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
        """Build one diagnostic key/value value."""

        item = KeyValue()
        item.key = name
        item.value = str(value)

        return item

    def publish_diagnostics(self) -> None:
        """Publish diagnostics without altering the reference."""

        diagnostic_array = DiagnosticArray()

        diagnostic_array.header.stamp = (
            self.get_clock().now().to_msg()
        )

        status = DiagnosticStatus()

        status.name = (
            'humanoid_control/'
            'standing_reference_generator'
        )

        status.hardware_id = 'ASIMOV_v1'

        if not self.configuration_valid:
            status.level = DiagnosticStatus.ERROR
        elif not self.last_reference_valid:
            status.level = DiagnosticStatus.WARN
        elif (
            self.last_reference_mode
            == StandingReferenceState.MODE_RECOVERY
        ):
            status.level = DiagnosticStatus.WARN
        else:
            status.level = DiagnosticStatus.OK

        status.message = self.last_status_message

        status.values = [
            self.diagnostic_value(
                'reference_valid',
                self.last_reference_valid,
            ),
            self.diagnostic_value(
                'reference_mode',
                self.last_reference_mode,
            ),
            self.diagnostic_value(
                'current_margin_m',
                self.last_current_margin_m,
            ),
            self.diagnostic_value(
                'target_margin_m',
                self.last_target_margin_m,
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
    """Run the standing-reference generator."""

    rclpy.init(args=args)

    node = StandingReferenceGenerator()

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
