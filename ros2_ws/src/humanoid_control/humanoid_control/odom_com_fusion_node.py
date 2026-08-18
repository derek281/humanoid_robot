#!/usr/bin/env python3

from __future__ import annotations

import math
from collections import deque
from typing import Deque, Optional, Tuple

import rclpy
from builtin_interfaces.msg import Time
from rclpy.node import Node

from humanoid_control_msgs.msg import (
    ComState,
    FloatingBaseState,
    OdomComState,
)


Vector3Tuple = Tuple[float, float, float]
QuaternionTuple = Tuple[float, float, float, float]


def _stamp_to_ns(stamp: Time) -> int:
    return (
        int(stamp.sec) * 1_000_000_000
        + int(stamp.nanosec)
    )


def _ns_to_stamp(value_ns: int) -> Time:
    output = Time()
    output.sec = int(value_ns // 1_000_000_000)
    output.nanosec = int(value_ns % 1_000_000_000)
    return output


def _finite(values) -> bool:
    return all(math.isfinite(float(value)) for value in values)


def _normalize_quaternion(
    quaternion: QuaternionTuple,
) -> QuaternionTuple:
    x, y, z, w = quaternion

    norm = math.sqrt(
        x * x
        + y * y
        + z * z
        + w * w
    )

    if (
        not math.isfinite(norm)
        or norm <= 1.0e-12
    ):
        raise ValueError(
            "invalid zero/non-finite quaternion"
        )

    return (
        x / norm,
        y / norm,
        z / norm,
        w / norm,
    )


def _quaternion_multiply(
    first: QuaternionTuple,
    second: QuaternionTuple,
) -> QuaternionTuple:
    ax, ay, az, aw = first
    bx, by, bz, bw = second

    return (
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    )


def _rotate_vector(
    quaternion: QuaternionTuple,
    vector: Vector3Tuple,
) -> Vector3Tuple:
    qx, qy, qz, qw = _normalize_quaternion(
        quaternion
    )

    vx, vy, vz = vector

    tx = 2.0 * (qy * vz - qz * vy)
    ty = 2.0 * (qz * vx - qx * vz)
    tz = 2.0 * (qx * vy - qy * vx)

    return (
        vx + qw * tx + qy * tz - qz * ty,
        vy + qw * ty + qz * tx - qx * tz,
        vz + qw * tz + qx * ty - qy * tx,
    )


def _add(
    first: Vector3Tuple,
    second: Vector3Tuple,
) -> Vector3Tuple:
    return (
        first[0] + second[0],
        first[1] + second[1],
        first[2] + second[2],
    )


def _cross(
    first: Vector3Tuple,
    second: Vector3Tuple,
) -> Vector3Tuple:
    return (
        first[1] * second[2]
        - first[2] * second[1],
        first[2] * second[0]
        - first[0] * second[2],
        first[0] * second[1]
        - first[1] * second[0],
    )


def _point_tuple(point) -> Vector3Tuple:
    return (
        float(point.x),
        float(point.y),
        float(point.z),
    )


def _vector_tuple(vector) -> Vector3Tuple:
    return (
        float(vector.x),
        float(vector.y),
        float(vector.z),
    )


def _quaternion_tuple(message) -> QuaternionTuple:
    return (
        float(message.x),
        float(message.y),
        float(message.z),
        float(message.w),
    )


class OdomComFusionNode(Node):

    def __init__(self) -> None:
        super().__init__("odom_com_fusion")

        self.declare_parameter(
            "floating_base_topic",
            "/humanoid/state/floating_base",
        )
        self.declare_parameter(
            "local_com_topic",
            "/humanoid/state/com",
        )
        self.declare_parameter(
            "output_topic",
            "/humanoid/state/com_odom",
        )
        self.declare_parameter(
            "max_input_skew_sec",
            0.03,
        )
        self.declare_parameter(
            "max_source_age_sec",
            0.10,
        )
        self.declare_parameter(
            "minimum_com_height_m",
            0.05,
        )
        self.declare_parameter(
            "maximum_com_height_m",
            2.0,
        )
        self.declare_parameter(
            "pair_buffer_depth",
            16,
        )

        self.floating_base_topic = str(
            self.get_parameter(
                "floating_base_topic"
            ).value
        )
        self.local_com_topic = str(
            self.get_parameter(
                "local_com_topic"
            ).value
        )
        self.output_topic = str(
            self.get_parameter(
                "output_topic"
            ).value
        )

        self.max_input_skew_sec = float(
            self.get_parameter(
                "max_input_skew_sec"
            ).value
        )
        self.max_source_age_sec = float(
            self.get_parameter(
                "max_source_age_sec"
            ).value
        )
        self.minimum_com_height_m = float(
            self.get_parameter(
                "minimum_com_height_m"
            ).value
        )
        self.maximum_com_height_m = float(
            self.get_parameter(
                "maximum_com_height_m"
            ).value
        )

        pair_buffer_depth = int(
            self.get_parameter(
                "pair_buffer_depth"
            ).value
        )

        if pair_buffer_depth < 2:
            raise ValueError(
                "pair_buffer_depth must be >= 2"
            )

        if (
            not math.isfinite(
                self.max_input_skew_sec
            )
            or self.max_input_skew_sec <= 0.0
        ):
            raise ValueError(
                "max_input_skew_sec must be > 0"
            )

        if (
            not math.isfinite(
                self.max_source_age_sec
            )
            or self.max_source_age_sec <= 0.0
        ):
            raise ValueError(
                "max_source_age_sec must be > 0"
            )

        if (
            self.minimum_com_height_m <= 0.0
            or self.maximum_com_height_m
            <= self.minimum_com_height_m
        ):
            raise ValueError(
                "invalid CoM height limits"
            )

        self._floating_buffer: Deque[
            FloatingBaseState
        ] = deque(maxlen=pair_buffer_depth)

        self._com_buffer: Deque[
            ComState
        ] = deque(maxlen=pair_buffer_depth)

        self._sequence = 0
        self._last_pair_key = None
        self._last_published_com_key = None

        self._publisher = self.create_publisher(
            OdomComState,
            self.output_topic,
            10,
        )

        self.create_subscription(
            FloatingBaseState,
            self.floating_base_topic,
            self._on_floating_base,
            20,
        )

        self.create_subscription(
            ComState,
            self.local_com_topic,
            self._on_local_com,
            20,
        )

        self.get_logger().info(
            "Odom CoM fusion ready: "
            f"floating={self.floating_base_topic}, "
            f"local_com={self.local_com_topic}, "
            f"output={self.output_topic}, "
            f"max_skew={self.max_input_skew_sec:.3f}s"
        )

    def _on_floating_base(
        self,
        message: FloatingBaseState,
    ) -> None:
        self._floating_buffer.append(message)

        # A new floating-base sample may complete a pending
        # local-CoM/floating-base pair. Publication remains
        # limited to once per local CoM sample.
        if self._com_buffer:
            self._try_publish_for_com(
                self._com_buffer[-1]
            )

    def _on_local_com(
        self,
        message: ComState,
    ) -> None:
        self._com_buffer.append(message)

        self._try_publish_for_com(message)

    def _try_publish_for_com(
        self,
        local_com: ComState,
    ) -> None:
        com_stamp_ns = _stamp_to_ns(
            local_com.source_stamp
        )

        com_key = (
            int(local_com.sequence),
            com_stamp_ns,
        )

        if com_key == self._last_published_com_key:
            return

        counterpart = self._closest_floating(
            com_stamp_ns
        )

        if counterpart is None:
            return

        floating_stamp_ns = _stamp_to_ns(
            counterpart.header.stamp
        )

        input_skew_sec = abs(
            floating_stamp_ns - com_stamp_ns
        ) / 1_000_000_000.0

        # Do not publish a badly paired sample merely to
        # maintain the output rate. Wait for a closer
        # floating-base sample instead.
        if input_skew_sec > self.max_input_skew_sec:
            return

        self._publish_pair(
            counterpart,
            local_com,
        )

        self._last_published_com_key = com_key

    def _closest_com(
        self,
        target_ns: int,
    ) -> Optional[ComState]:
        if not self._com_buffer:
            return None

        return min(
            self._com_buffer,
            key=lambda message: abs(
                _stamp_to_ns(
                    message.source_stamp
                )
                - target_ns
            ),
        )

    def _closest_floating(
        self,
        target_ns: int,
    ) -> Optional[FloatingBaseState]:
        if not self._floating_buffer:
            return None

        return min(
            self._floating_buffer,
            key=lambda message: abs(
                _stamp_to_ns(
                    message.header.stamp
                )
                - target_ns
            ),
        )

    def _publish_pair(
        self,
        floating: FloatingBaseState,
        local_com: ComState,
    ) -> None:
        floating_stamp_ns = _stamp_to_ns(
            floating.header.stamp
        )
        com_stamp_ns = _stamp_to_ns(
            local_com.source_stamp
        )

        pair_key = (
            int(floating.epoch),
            int(floating.sequence),
            floating_stamp_ns,
            int(local_com.sequence),
            com_stamp_ns,
        )

        if pair_key == self._last_pair_key:
            return

        self._last_pair_key = pair_key

        output = OdomComState()

        output.header.frame_id = "odom"

        fused_stamp_ns = max(
            floating_stamp_ns,
            com_stamp_ns,
        )
        output.header.stamp = _ns_to_stamp(
            fused_stamp_ns
        )

        output.sequence = self._sequence
        self._sequence += 1

        output.floating_base_sequence = int(
            floating.sequence
        )
        output.floating_base_epoch = int(
            floating.epoch
        )
        output.local_com_sequence = int(
            local_com.sequence
        )

        output.floating_base_stamp = (
            floating.header.stamp
        )
        output.com_source_stamp = (
            local_com.source_stamp
        )

        now_ns = int(
            self.get_clock().now().nanoseconds
        )

        floating_age_raw = (
            now_ns - floating_stamp_ns
        ) * 1.0e-9

        com_age_raw = (
            now_ns - com_stamp_ns
        ) * 1.0e-9

        output.floating_base_age_sec = max(
            0.0,
            floating_age_raw,
        )
        output.com_age_sec = max(
            0.0,
            com_age_raw,
        )

        output.input_skew_sec = abs(
            floating_stamp_ns - com_stamp_ns
        ) * 1.0e-9

        floating_valid = bool(
            floating.header.frame_id == "odom"
            and floating.estimator_mode
            == FloatingBaseState.MODE_READY
            and floating.orientation_valid
            and floating.angular_velocity_valid
            and floating.linear_velocity_valid
            and floating.position_valid
            and floating.height_valid
            and floating.timing_valid
            and floating.complete_state_valid
        )

        local_valid = bool(
            local_com.header.frame_id
            == "pelvis_link"
            and local_com.robot_model_valid
            and local_com.synchronized_inputs
            and local_com.pelvis_attitude_valid
            and local_com.velocity_valid
            and local_com.estimate_valid
        )

        timing_valid = bool(
            floating_stamp_ns > 0
            and com_stamp_ns > 0
            and floating_age_raw >= 0.0
            and com_age_raw >= 0.0
            and floating_age_raw
            <= self.max_source_age_sec
            and com_age_raw
            <= self.max_source_age_sec
            and output.input_skew_sec
            <= self.max_input_skew_sec
        )

        output.floating_base_valid = (
            floating_valid
        )
        output.local_com_valid = local_valid
        output.timing_valid = timing_valid

        position_valid = False
        velocity_valid = False
        height_valid = False

        try:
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

            base_position = _point_tuple(
                base_pose.position
            )
            pelvis_relative_position = (
                _point_tuple(
                    pelvis_relative_pose.position
                )
            )

            base_q = _normalize_quaternion(
                _quaternion_tuple(
                    base_pose.orientation
                )
            )

            pelvis_relative_q = (
                _normalize_quaternion(
                    _quaternion_tuple(
                        pelvis_relative_pose.orientation
                    )
                )
            )

            pelvis_q = _normalize_quaternion(
                _quaternion_multiply(
                    base_q,
                    pelvis_relative_q,
                )
            )

            pelvis_position_odom = _add(
                base_position,
                _rotate_vector(
                    base_q,
                    pelvis_relative_position,
                ),
            )

            pelvis_twist = (
                floating
                .pelvis_twist_in_pelvis
                .twist
            )

            pelvis_linear_velocity_odom = (
                _rotate_vector(
                    pelvis_q,
                    _vector_tuple(
                        pelvis_twist.linear
                    ),
                )
            )

            pelvis_angular_velocity_odom = (
                _rotate_vector(
                    pelvis_q,
                    _vector_tuple(
                        pelvis_twist.angular
                    ),
                )
            )

            com_offset_odom = _rotate_vector(
                pelvis_q,
                _point_tuple(
                    local_com.position_pelvis
                ),
            )

            relative_com_velocity_odom = (
                _rotate_vector(
                    pelvis_q,
                    _vector_tuple(
                        local_com.velocity_pelvis
                    ),
                )
            )

            com_position_odom = _add(
                pelvis_position_odom,
                com_offset_odom,
            )

            rotational_velocity = _cross(
                pelvis_angular_velocity_odom,
                com_offset_odom,
            )

            com_velocity_odom = _add(
                _add(
                    pelvis_linear_velocity_odom,
                    rotational_velocity,
                ),
                relative_com_velocity_odom,
            )

            support_plane_z = float(
                base_pose.position.z
            )

            com_height = (
                float(com_position_odom[2])
                - support_plane_z
            )

            all_position_values = (
                *pelvis_position_odom,
                *com_position_odom,
                support_plane_z,
                com_height,
            )

            all_velocity_values = (
                *pelvis_linear_velocity_odom,
                *pelvis_angular_velocity_odom,
                *com_velocity_odom,
            )

            position_valid = bool(
                floating_valid
                and local_valid
                and _finite(
                    all_position_values
                )
            )

            velocity_valid = bool(
                floating_valid
                and local_valid
                and _finite(
                    all_velocity_values
                )
            )

            height_valid = bool(
                position_valid
                and self.minimum_com_height_m
                <= com_height
                <= self.maximum_com_height_m
            )

            output.pelvis_position_odom.x = (
                pelvis_position_odom[0]
            )
            output.pelvis_position_odom.y = (
                pelvis_position_odom[1]
            )
            output.pelvis_position_odom.z = (
                pelvis_position_odom[2]
            )

            (
                output
                .pelvis_linear_velocity_odom
                .x
            ) = pelvis_linear_velocity_odom[0]
            (
                output
                .pelvis_linear_velocity_odom
                .y
            ) = pelvis_linear_velocity_odom[1]
            (
                output
                .pelvis_linear_velocity_odom
                .z
            ) = pelvis_linear_velocity_odom[2]

            (
                output
                .pelvis_angular_velocity_odom
                .x
            ) = pelvis_angular_velocity_odom[0]
            (
                output
                .pelvis_angular_velocity_odom
                .y
            ) = pelvis_angular_velocity_odom[1]
            (
                output
                .pelvis_angular_velocity_odom
                .z
            ) = pelvis_angular_velocity_odom[2]

            output.position_odom.x = (
                com_position_odom[0]
            )
            output.position_odom.y = (
                com_position_odom[1]
            )
            output.position_odom.z = (
                com_position_odom[2]
            )

            output.velocity_odom.x = (
                com_velocity_odom[0]
            )
            output.velocity_odom.y = (
                com_velocity_odom[1]
            )
            output.velocity_odom.z = (
                com_velocity_odom[2]
            )

            output.support_plane_z_odom = (
                support_plane_z
            )
            output.height_above_support_m = (
                com_height
            )

        except (
            ValueError,
            TypeError,
            OverflowError,
        ) as error:
            self.get_logger().warning(
                "Odom CoM transform rejected: "
                f"{error}"
            )

        output.position_valid = position_valid
        output.velocity_valid = velocity_valid
        output.height_valid = height_valid

        output.estimate_valid = bool(
            floating_valid
            and local_valid
            and timing_valid
            and position_valid
            and velocity_valid
            and height_valid
        )

        if not floating_valid:
            reason = "floating-base input invalid"
        elif not local_valid:
            reason = "local CoM input invalid"
        elif not timing_valid:
            reason = "floating/CoM timing invalid"
        elif not position_valid:
            reason = "odom CoM position invalid"
        elif not velocity_valid:
            reason = "odom CoM velocity invalid"
        elif not height_valid:
            reason = "CoM support-plane height invalid"
        else:
            reason = "odom-frame CoM valid"

        output.status_reason = reason

        self._publisher.publish(output)


def main(args=None) -> None:
    rclpy.init(args=args)

    node = OdomComFusionNode()

    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
