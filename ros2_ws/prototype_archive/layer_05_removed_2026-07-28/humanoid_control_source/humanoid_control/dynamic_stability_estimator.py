#!/usr/bin/env python3

"""
F/T-independent dynamic stability estimator for ASIMOV v1.

Mandatory inputs
----------------
/humanoid/state/com
    humanoid_control_msgs/msg/ComState

/humanoid/state/support_polygon
    humanoid_control_msgs/msg/SupportPolygonState

Output
------
/humanoid/state/dynamic_stability
    humanoid_control_msgs/msg/StabilityState

The node never subscribes to F/T, wrench, force-z, CoP, simulator contact,
or simulator floating-base state. It calculates geometry only from the
accepted COM and support-polygon contracts.
"""

from __future__ import annotations

from collections import deque
import math
from typing import Deque, Iterable, List, Optional, Sequence, Tuple

import rclpy
from diagnostic_msgs.msg import (
    DiagnosticArray,
    DiagnosticStatus,
    KeyValue,
)
from geometry_msgs.msg import Point, Vector3
from humanoid_control_msgs.msg import (
    ComState,
    StabilityState,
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


def stamp_to_nanoseconds(stamp) -> int:
    """Convert a ROS Time-like message to integer nanoseconds."""

    return (
        int(stamp.sec) * 1_000_000_000
        + int(stamp.nanosec)
    )


def copy_stamp(destination, source) -> None:
    """Copy one ROS timestamp message into another."""

    destination.sec = int(source.sec)
    destination.nanosec = int(source.nanosec)


def finite_values(
    values: Iterable[float],
) -> bool:
    """Return True only when every value is finite."""

    return all(
        math.isfinite(float(value))
        for value in values
    )


def cross2(
    vector_a: Point2,
    vector_b: Point2,
) -> float:
    """Return the scalar two-dimensional cross product."""

    return (
        vector_a[0] * vector_b[1]
        - vector_a[1] * vector_b[0]
    )


def subtract(
    point_a: Point2,
    point_b: Point2,
) -> Point2:
    """Return point_a minus point_b."""

    return (
        point_a[0] - point_b[0],
        point_a[1] - point_b[1],
    )


def polygon_signed_area(
    points: Sequence[Point2],
) -> float:
    """Return signed polygon area."""

    if len(points) < 3:
        return 0.0

    twice_area = 0.0

    for index, point in enumerate(points):
        next_point = points[
            (index + 1) % len(points)
        ]

        twice_area += (
            point[0] * next_point[1]
            - next_point[0] * point[1]
        )

    return 0.5 * twice_area


def normalized_polygon(
    points: Sequence[Point2],
) -> List[Point2]:
    """Remove non-finite and consecutive duplicate vertices."""

    output: List[Point2] = []

    for x_value, y_value in points:
        point = (
            float(x_value),
            float(y_value),
        )

        if not finite_values(point):
            continue

        if (
            output
            and math.hypot(
                point[0] - output[-1][0],
                point[1] - output[-1][1],
            )
            < 1.0e-9
        ):
            continue

        output.append(point)

    if (
        len(output) >= 2
        and math.hypot(
            output[0][0] - output[-1][0],
            output[0][1] - output[-1][1],
        )
        < 1.0e-9
    ):
        output.pop()

    return output


def polygon_is_convex(
    points: Sequence[Point2],
    tolerance: float = 1.0e-10,
) -> bool:
    """Return True for a non-degenerate convex polygon."""

    if len(points) < 3:
        return False

    sign = 0

    for index in range(len(points)):
        point_a = points[index]
        point_b = points[
            (index + 1) % len(points)
        ]
        point_c = points[
            (index + 2) % len(points)
        ]

        edge_ab = subtract(
            point_b,
            point_a,
        )

        edge_bc = subtract(
            point_c,
            point_b,
        )

        turn = cross2(
            edge_ab,
            edge_bc,
        )

        if abs(turn) <= tolerance:
            continue

        current_sign = (
            1 if turn > 0.0 else -1
        )

        if sign == 0:
            sign = current_sign

        elif sign != current_sign:
            return False

    return (
        sign != 0
        and abs(
            polygon_signed_area(points)
        )
        > tolerance
    )


def closest_point_on_segment(
    point: Point2,
    start: Point2,
    end: Point2,
) -> Tuple[Point2, float]:
    """Return the closest segment point and distance."""

    segment_x = end[0] - start[0]
    segment_y = end[1] - start[1]

    segment_length_squared = (
        segment_x * segment_x
        + segment_y * segment_y
    )

    if segment_length_squared <= 1.0e-18:
        closest = start

    else:
        parameter = (
            (
                point[0] - start[0]
            ) * segment_x
            + (
                point[1] - start[1]
            ) * segment_y
        ) / segment_length_squared

        parameter = max(
            0.0,
            min(
                1.0,
                parameter,
            ),
        )

        closest = (
            start[0]
            + parameter * segment_x,
            start[1]
            + parameter * segment_y,
        )

    distance = math.hypot(
        point[0] - closest[0],
        point[1] - closest[1],
    )

    return closest, distance


def point_inside_polygon(
    point: Point2,
    polygon: Sequence[Point2],
    boundary_tolerance: float = 1.0e-9,
) -> bool:
    """Return True when a point is inside or on a polygon."""

    if len(polygon) < 3:
        return False

    inside = False

    for index, start in enumerate(polygon):
        end = polygon[
            (index + 1) % len(polygon)
        ]

        (
            _,
            boundary_distance,
        ) = closest_point_on_segment(
            point,
            start,
            end,
        )

        if (
            boundary_distance
            <= boundary_tolerance
        ):
            return True

        crosses_horizontal_ray = (
            start[1] > point[1]
        ) != (
            end[1] > point[1]
        )

        if crosses_horizontal_ray:
            intersection_x = (
                start[0]
                + (
                    point[1] - start[1]
                )
                * (
                    end[0] - start[0]
                )
                / (
                    end[1] - start[1]
                )
            )

            if point[0] < intersection_x:
                inside = not inside

    return inside


def signed_margin_to_polygon(
    point: Point2,
    polygon: Sequence[Point2],
) -> Tuple[
    float,
    Point2,
    int,
    bool,
]:
    """
    Return signed distance, closest point, edge index, and inside flag.

    Positive margin means inside.
    Negative margin means outside.
    """

    if len(polygon) < 3:
        return (
            math.nan,
            (
                math.nan,
                math.nan,
            ),
            0,
            False,
        )

    minimum_distance = math.inf

    closest_point = (
        math.nan,
        math.nan,
    )

    closest_edge_index = 0

    for index, start in enumerate(polygon):
        end = polygon[
            (index + 1) % len(polygon)
        ]

        (
            candidate_point,
            candidate_distance,
        ) = closest_point_on_segment(
            point,
            start,
            end,
        )

        if (
            candidate_distance
            < minimum_distance
        ):
            minimum_distance = (
                candidate_distance
            )

            closest_point = (
                candidate_point
            )

            closest_edge_index = index

    inside = point_inside_polygon(
        point,
        polygon,
    )

    if minimum_distance <= 1.0e-9:
        signed_margin = 0.0

    elif inside:
        signed_margin = minimum_distance

    else:
        signed_margin = -minimum_distance

    return (
        signed_margin,
        closest_point,
        closest_edge_index,
        inside,
    )


def ray_time_to_polygon_boundary(
    point: Point2,
    velocity: Point2,
    polygon: Sequence[Point2],
) -> float:
    """
    Return the first positive boundary crossing time.

    The calculation assumes constant planar COM velocity.
    -1 means that no finite crossing was found.
    """

    if len(polygon) < 3:
        return -1.0

    if (
        math.hypot(
            velocity[0],
            velocity[1],
        )
        <= 1.0e-9
    ):
        return -1.0

    best_time = math.inf

    for index, segment_start in enumerate(
        polygon
    ):
        segment_end = polygon[
            (index + 1) % len(polygon)
        ]

        segment_vector = subtract(
            segment_end,
            segment_start,
        )

        start_offset = subtract(
            segment_start,
            point,
        )

        denominator = cross2(
            velocity,
            segment_vector,
        )

        if abs(denominator) <= 1.0e-12:
            continue

        ray_parameter = (
            cross2(
                start_offset,
                segment_vector,
            )
            / denominator
        )

        segment_parameter = (
            cross2(
                start_offset,
                velocity,
            )
            / denominator
        )

        if (
            ray_parameter > 1.0e-9
            and -1.0e-9
            <= segment_parameter
            <= 1.0 + 1.0e-9
        ):
            best_time = min(
                best_time,
                ray_parameter,
            )

    if math.isfinite(best_time):
        return best_time

    return -1.0


class DynamicStabilityEstimator(Node):
    """Calculate static and velocity-aware stability metrics."""

    def __init__(self) -> None:
        super().__init__(
            'dynamic_stability_estimator'
        )

        # ----------------------------------------------------------
        # ROS interfaces.
        # ----------------------------------------------------------
        self.declare_parameter(
            'com_topic',
            '/humanoid/state/com',
        )

        self.declare_parameter(
            'support_polygon_topic',
            '/humanoid/state/support_polygon',
        )

        self.declare_parameter(
            'output_topic',
            '/humanoid/state/dynamic_stability',
        )

        self.declare_parameter(
            'required_frame_id',
            'pelvis_level',
        )

        # ----------------------------------------------------------
        # Timestamp and geometry validity.
        # ----------------------------------------------------------
        self.declare_parameter(
            'com_history_depth',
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
            'minimum_polygon_area_m2',
            0.0010,
        )

        # ----------------------------------------------------------
        # Stability classification.
        # ----------------------------------------------------------
        self.declare_parameter(
            'prediction_horizon_sec',
            0.250,
        )

        self.declare_parameter(
            'warning_margin_m',
            0.020,
        )

        self.declare_parameter(
            'stationary_speed_mps',
            0.005,
        )

        self.declare_parameter(
            'diagnostic_rate_hz',
            10.0,
        )

        self.com_topic = str(
            self.get_parameter(
                'com_topic'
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

        self.com_history_depth = int(
            self.get_parameter(
                'com_history_depth'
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

        self.minimum_polygon_area_m2 = float(
            self.get_parameter(
                'minimum_polygon_area_m2'
            ).value
        )

        self.prediction_horizon_sec = float(
            self.get_parameter(
                'prediction_horizon_sec'
            ).value
        )

        self.warning_margin_m = float(
            self.get_parameter(
                'warning_margin_m'
            ).value
        )

        self.stationary_speed_mps = float(
            self.get_parameter(
                'stationary_speed_mps'
            ).value
        )

        self.diagnostic_rate_hz = float(
            self.get_parameter(
                'diagnostic_rate_hz'
            ).value
        )

        configuration_errors: List[str] = []

        if not self.com_topic:
            configuration_errors.append(
                'com_topic is empty'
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

        if self.com_history_depth < 2:
            configuration_errors.append(
                'com_history_depth must be at least 2'
            )

        if self.max_input_skew_sec < 0.0:
            configuration_errors.append(
                'max_input_skew_sec cannot be negative'
            )

        if self.max_source_age_sec <= 0.0:
            configuration_errors.append(
                'max_source_age_sec must be positive'
            )

        if self.minimum_polygon_area_m2 <= 0.0:
            configuration_errors.append(
                'minimum_polygon_area_m2 must be positive'
            )

        if self.prediction_horizon_sec <= 0.0:
            configuration_errors.append(
                'prediction_horizon_sec must be positive'
            )

        if self.warning_margin_m < 0.0:
            configuration_errors.append(
                'warning_margin_m cannot be negative'
            )

        if self.stationary_speed_mps < 0.0:
            configuration_errors.append(
                'stationary_speed_mps cannot be negative'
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

        self.com_subscription = (
            self.create_subscription(
                ComState,
                self.com_topic,
                self.com_callback,
                state_qos,
            )
        )

        self.support_subscription = (
            self.create_subscription(
                SupportPolygonState,
                self.support_polygon_topic,
                self.support_callback,
                state_qos,
            )
        )

        self.output_publisher = (
            self.create_publisher(
                StabilityState,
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

        self.diagnostic_timer = (
            self.create_timer(
                1.0
                / max(
                    self.diagnostic_rate_hz,
                    1.0e-6,
                ),
                self.publish_diagnostics,
            )
        )

        # Keep recent COM states so each support polygon can be
        # paired with the temporally closest kinematic estimate.
        self.com_history: Deque[ComState] = deque(
            maxlen=self.com_history_depth
        )

        self.sequence = 0

        self.last_source_age_sec = math.nan
        self.last_input_skew_sec = math.nan
        self.last_static_margin_m = math.nan
        self.last_predicted_margin_m = math.nan
        self.last_planar_speed_mps = math.nan

        self.last_risk_level = (
            StabilityState.RISK_UNKNOWN
        )

        self.last_estimate_valid = False

        self.last_status_message = (
            self.initial_status_message()
        )

        if self.configuration_valid:
            self.get_logger().info(
                'Started dynamic-stability estimator: '
                'ComState + SupportPolygonState only, '
                'signed static margin and '
                'constant-velocity prediction, '
                'no F/T feedback.'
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
            'Waiting for ComState '
            'and SupportPolygonState'
        )

    def com_callback(
        self,
        message: ComState,
    ) -> None:
        """Store the newest accepted COM state."""

        self.com_history.append(message)

    def validate_inputs(
        self,
        com_state: ComState,
        support_state: SupportPolygonState,
    ) -> Tuple[
        bool,
        str,
        float,
        float,
        bool,
        bool,
        List[Point2],
    ]:
        """Validate state, frames, timestamps, and polygon geometry."""

        if not self.configuration_valid:
            return (
                False,
                'Configuration fault: '
                f'{self.configuration_fault}',
                math.nan,
                math.nan,
                False,
                False,
                [],
            )

        if not com_state.estimate_valid:
            return (
                False,
                'ComState estimate is invalid',
                math.nan,
                math.nan,
                False,
                False,
                [],
            )

        if (
            not support_state.estimate_valid
            or not support_state.polygon_valid
        ):
            return (
                False,
                'SupportPolygonState estimate is invalid',
                math.nan,
                math.nan,
                False,
                False,
                [],
            )

        frames_consistent = (
            bool(
                com_state.level_frame_id
            )
            and (
                com_state.level_frame_id
                == support_state.header.frame_id
            )
            and (
                support_state.header.frame_id
                == self.required_frame_id
            )
        )

        if not frames_consistent:
            return (
                False,
                'Frame mismatch: '
                f'COM={com_state.level_frame_id}, '
                f'support='
                f'{support_state.header.frame_id}, '
                f'required='
                f'{self.required_frame_id}',
                math.nan,
                math.nan,
                False,
                False,
                [],
            )

        com_source_ns = stamp_to_nanoseconds(
            com_state.source_stamp
        )

        support_source_ns = (
            stamp_to_nanoseconds(
                support_state.source_stamp
            )
        )

        if (
            com_source_ns <= 0
            or support_source_ns <= 0
        ):
            return (
                False,
                'Input source timestamp is zero',
                math.nan,
                math.nan,
                True,
                False,
                [],
            )

        input_skew_sec = abs(
            com_source_ns
            - support_source_ns
        ) * 1.0e-9

        if (
            input_skew_sec
            > self.max_input_skew_sec
        ):
            return (
                False,
                'Input timestamp skew is too large: '
                f'{input_skew_sec:.6f} s',
                math.nan,
                input_skew_sec,
                True,
                False,
                [],
            )

        oldest_source_ns = min(
            com_source_ns,
            support_source_ns,
        )

        source_age_sec = (
            self.get_clock().now().nanoseconds
            - oldest_source_ns
        ) * 1.0e-9

        if (
            source_age_sec
            < -self.future_tolerance_sec
        ):
            return (
                False,
                'Input source timestamp is '
                'too far in the future: '
                f'{source_age_sec:.6f} s',
                source_age_sec,
                input_skew_sec,
                True,
                False,
                [],
            )

        if (
            source_age_sec
            > self.max_source_age_sec
        ):
            return (
                False,
                'Input source is stale: '
                f'{source_age_sec:.6f} s',
                source_age_sec,
                input_skew_sec,
                True,
                False,
                [],
            )

        if not finite_values(
            [
                com_state.position_level.x,
                com_state.position_level.y,
                com_state.position_level.z,
                com_state.velocity_level.x,
                com_state.velocity_level.y,
                com_state.velocity_level.z,
            ]
        ):
            return (
                False,
                'COM position or velocity is non-finite',
                source_age_sec,
                input_skew_sec,
                True,
                False,
                [],
            )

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

        convex = polygon_is_convex(
            polygon
        )

        if len(polygon) < 3:
            return (
                False,
                'Support polygon contains fewer '
                'than three vertices',
                source_age_sec,
                input_skew_sec,
                True,
                False,
                polygon,
            )

        area_m2 = abs(
            polygon_signed_area(
                polygon
            )
        )

        if not convex:
            return (
                False,
                'Support polygon is not convex',
                source_age_sec,
                input_skew_sec,
                True,
                False,
                polygon,
            )

        if (
            area_m2
            < self.minimum_polygon_area_m2
        ):
            return (
                False,
                'Support polygon area is too small: '
                f'{area_m2:.6f} m^2',
                source_age_sec,
                input_skew_sec,
                True,
                True,
                polygon,
            )

        return (
            True,
            'Inputs valid',
            source_age_sec,
            input_skew_sec,
            True,
            True,
            polygon,
        )

    def invalid_message(
        self,
        com_state: Optional[ComState],
        support_state: SupportPolygonState,
        status_message: str,
        source_age_sec: float,
        input_skew_sec: float,
        frames_consistent: bool,
        polygon_convex: bool,
    ) -> StabilityState:
        """Build a fail-closed invalid output."""

        output = StabilityState()

        output.header.stamp = (
            self.get_clock().now().to_msg()
        )

        output.header.frame_id = (
            self.required_frame_id
        )

        self.sequence += 1
        output.sequence = self.sequence

        if com_state is not None:
            copy_stamp(
                output.com_source_stamp,
                com_state.source_stamp,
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

        output.risk_level = (
            StabilityState.RISK_UNKNOWN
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

        output.prediction_horizon_sec = (
            self.prediction_horizon_sec
        )

        output.com_projection.x = math.nan
        output.com_projection.y = math.nan
        output.com_projection.z = 0.0

        output.com_planar_velocity.x = math.nan
        output.com_planar_velocity.y = math.nan
        output.com_planar_velocity.z = 0.0

        output.predicted_com_projection.x = (
            math.nan
        )

        output.predicted_com_projection.y = (
            math.nan
        )

        output.predicted_com_projection.z = 0.0

        output.closest_boundary_point.x = (
            math.nan
        )

        output.closest_boundary_point.y = (
            math.nan
        )

        output.closest_boundary_point.z = 0.0

        output.static_margin_m = math.nan
        output.predicted_margin_m = math.nan
        output.margin_rate_mps = math.nan
        output.distance_to_centroid_m = math.nan
        output.planar_speed_mps = math.nan

        output.time_to_boundary_sec = -1.0

        output.polygon_area_m2 = float(
            support_state.area_m2
        )

        output.frames_consistent = bool(
            frames_consistent
        )

        output.synchronized_inputs = False

        output.polygon_convex = bool(
            polygon_convex
        )

        output.com_inside_support = False
        output.predicted_com_inside_support = False

        output.stable = False
        output.warning = False
        output.unstable = False

        output.estimate_valid = False
        output.status_message = status_message

        return output

    def support_callback(
        self,
        support_state: SupportPolygonState,
    ) -> None:
        """Calculate current and predicted stability margins."""

        if not self.com_history:
            output = self.invalid_message(
                None,
                support_state,
                'Waiting for ComState',
                math.nan,
                math.nan,
                False,
                False,
            )

            self.output_publisher.publish(
                output
            )

            self.update_last_state(
                output
            )

            return

        # SupportPolygonState.source_stamp identifies the
        # committed contact/kinematic sample used to generate
        # this polygon. Select the closest retained COM sample
        # instead of comparing against the newest COM state.
        support_source_ns = stamp_to_nanoseconds(
            support_state.source_stamp
        )

        com_state = min(
            self.com_history,
            key=lambda candidate: abs(
                stamp_to_nanoseconds(
                    candidate.source_stamp
                )
                - support_source_ns
            ),
        )

        (
            inputs_valid,
            input_status,
            source_age_sec,
            input_skew_sec,
            frames_consistent,
            polygon_convex,
            polygon,
        ) = self.validate_inputs(
            com_state,
            support_state,
        )

        if not inputs_valid:
            output = self.invalid_message(
                com_state,
                support_state,
                input_status,
                source_age_sec,
                input_skew_sec,
                frames_consistent,
                polygon_convex,
            )

            self.output_publisher.publish(
                output
            )

            self.update_last_state(
                output
            )

            return

        com_point = (
            float(
                com_state.position_level.x
            ),
            float(
                com_state.position_level.y
            ),
        )

        velocity = (
            float(
                com_state.velocity_level.x
            ),
            float(
                com_state.velocity_level.y
            ),
        )

        predicted_point = (
            com_point[0]
            + velocity[0]
            * self.prediction_horizon_sec,
            com_point[1]
            + velocity[1]
            * self.prediction_horizon_sec,
        )

        (
            static_margin_m,
            closest_point,
            closest_edge_index,
            inside,
        ) = signed_margin_to_polygon(
            com_point,
            polygon,
        )

        (
            predicted_margin_m,
            _,
            _,
            predicted_inside,
        ) = signed_margin_to_polygon(
            predicted_point,
            polygon,
        )

        planar_speed_mps = math.hypot(
            velocity[0],
            velocity[1],
        )

        margin_rate_mps = (
            predicted_margin_m
            - static_margin_m
        ) / self.prediction_horizon_sec

        distance_to_centroid_m = math.hypot(
            com_point[0]
            - float(
                support_state.centroid.x
            ),
            com_point[1]
            - float(
                support_state.centroid.y
            ),
        )

        if (
            inside
            and planar_speed_mps
            > self.stationary_speed_mps
        ):
            time_to_boundary_sec = (
                ray_time_to_polygon_boundary(
                    com_point,
                    velocity,
                    polygon,
                )
            )

        else:
            time_to_boundary_sec = -1.0

        unstable = not inside

        warning = (
            inside
            and (
                static_margin_m
                < self.warning_margin_m
                or not predicted_inside
                or predicted_margin_m
                < self.warning_margin_m
            )
        )

        stable = (
            inside
            and not warning
        )

        if unstable:
            risk_level = (
                StabilityState.RISK_UNSTABLE
            )

            classification = 'UNSTABLE'

        elif warning:
            risk_level = (
                StabilityState.RISK_WARNING
            )

            classification = 'WARNING'

        else:
            risk_level = (
                StabilityState.RISK_STABLE
            )

            classification = 'STABLE'

        output = StabilityState()

        output.header.stamp = (
            self.get_clock().now().to_msg()
        )

        output.header.frame_id = (
            support_state.header.frame_id
        )

        self.sequence += 1
        output.sequence = self.sequence

        copy_stamp(
            output.com_source_stamp,
            com_state.source_stamp,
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

        output.risk_level = int(
            risk_level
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

        output.com_projection = Point(
            x=com_point[0],
            y=com_point[1],
            z=0.0,
        )

        output.com_planar_velocity = Vector3(
            x=velocity[0],
            y=velocity[1],
            z=0.0,
        )

        output.predicted_com_projection = Point(
            x=predicted_point[0],
            y=predicted_point[1],
            z=0.0,
        )

        output.prediction_horizon_sec = float(
            self.prediction_horizon_sec
        )

        output.closest_boundary_point = Point(
            x=closest_point[0],
            y=closest_point[1],
            z=0.0,
        )

        output.closest_edge_index = int(
            closest_edge_index
        )

        output.static_margin_m = float(
            static_margin_m
        )

        output.predicted_margin_m = float(
            predicted_margin_m
        )

        output.margin_rate_mps = float(
            margin_rate_mps
        )

        output.distance_to_centroid_m = float(
            distance_to_centroid_m
        )

        output.planar_speed_mps = float(
            planar_speed_mps
        )

        output.time_to_boundary_sec = float(
            time_to_boundary_sec
        )

        output.polygon_area_m2 = float(
            support_state.area_m2
        )

        output.frames_consistent = True
        output.synchronized_inputs = True
        output.polygon_convex = True

        output.com_inside_support = bool(
            inside
        )

        output.predicted_com_inside_support = bool(
            predicted_inside
        )

        output.stable = bool(
            stable
        )

        output.warning = bool(
            warning
        )

        output.unstable = bool(
            unstable
        )

        # Calculation validity is independent of stability classification.
        output.estimate_valid = True

        output.status_message = (
            f'{classification}: '
            f'static_margin='
            f'{static_margin_m:.6f} m, '
            f'predicted_margin='
            f'{predicted_margin_m:.6f} m at '
            f'{self.prediction_horizon_sec:.3f} s, '
            f'planar_speed='
            f'{planar_speed_mps:.6f} m/s'
        )

        self.output_publisher.publish(
            output
        )

        self.update_last_state(
            output
        )

    def update_last_state(
        self,
        output: StabilityState,
    ) -> None:
        """Store concise values for diagnostics."""

        self.last_source_age_sec = float(
            output.source_age_sec
        )

        self.last_input_skew_sec = float(
            output.input_skew_sec
        )

        self.last_static_margin_m = float(
            output.static_margin_m
        )

        self.last_predicted_margin_m = float(
            output.predicted_margin_m
        )

        self.last_planar_speed_mps = float(
            output.planar_speed_mps
        )

        self.last_risk_level = int(
            output.risk_level
        )

        self.last_estimate_valid = bool(
            output.estimate_valid
        )

        self.last_status_message = str(
            output.status_message
        )

    def reset_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """Clear cached COM input and wait for fresh inputs."""

        del request

        self.com_history.clear()

        self.last_source_age_sec = math.nan
        self.last_input_skew_sec = math.nan
        self.last_static_margin_m = math.nan
        self.last_predicted_margin_m = math.nan
        self.last_planar_speed_mps = math.nan

        self.last_risk_level = (
            StabilityState.RISK_UNKNOWN
        )

        self.last_estimate_valid = False

        self.last_status_message = (
            self.initial_status_message()
        )

        response.success = (
            self.configuration_valid
        )

        if response.success:
            response.message = (
                'Dynamic-stability estimator reset; '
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
        """Build one diagnostic key/value entry."""

        item = KeyValue()
        item.key = name
        item.value = str(value)

        return item

    def publish_diagnostics(self) -> None:
        """Publish health without affecting control calculations."""

        diagnostic_array = DiagnosticArray()

        diagnostic_array.header.stamp = (
            self.get_clock().now().to_msg()
        )

        status = DiagnosticStatus()

        status.name = (
            'humanoid_control/'
            'dynamic_stability_estimator'
        )

        status.hardware_id = 'ASIMOV_v1'

        if not self.configuration_valid:
            status.level = (
                DiagnosticStatus.ERROR
            )

        elif self.last_estimate_valid:
            status.level = (
                DiagnosticStatus.OK
            )

        else:
            status.level = (
                DiagnosticStatus.WARN
            )

        status.message = (
            self.last_status_message
        )

        status.values = [
            self.diagnostic_value(
                'source_age_sec',
                self.last_source_age_sec,
            ),
            self.diagnostic_value(
                'input_skew_sec',
                self.last_input_skew_sec,
            ),
            self.diagnostic_value(
                'static_margin_m',
                self.last_static_margin_m,
            ),
            self.diagnostic_value(
                'predicted_margin_m',
                self.last_predicted_margin_m,
            ),
            self.diagnostic_value(
                'planar_speed_mps',
                self.last_planar_speed_mps,
            ),
            self.diagnostic_value(
                'risk_level',
                self.last_risk_level,
            ),
            self.diagnostic_value(
                'estimate_valid',
                self.last_estimate_valid,
            ),
            self.diagnostic_value(
                'ft_feedback_used',
                False,
            ),
        ]

        diagnostic_array.status.append(
            status
        )

        self.diagnostic_publisher.publish(
            diagnostic_array
        )


def main(args=None) -> None:
    """Run the estimator until ROS shutdown."""

    rclpy.init(args=args)

    node = DynamicStabilityEstimator()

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
