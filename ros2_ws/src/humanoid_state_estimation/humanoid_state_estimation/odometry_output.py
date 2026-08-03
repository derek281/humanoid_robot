"""Pure FloatingBaseState to nav_msgs/Odometry conversion."""

from __future__ import annotations

from math import isfinite, sqrt
from typing import Sequence, Tuple

from humanoid_control_msgs.msg import FloatingBaseState
from nav_msgs.msg import Odometry


Vector3 = Tuple[float, float, float]
Quaternion = Tuple[float, float, float, float]
Matrix3 = Tuple[
    Tuple[float, float, float],
    Tuple[float, float, float],
    Tuple[float, float, float],
]


def _require_finite_vector(
    *,
    name: str,
    values: Sequence[float],
    length: int,
) -> Tuple[float, ...]:
    """Validate one fixed-size finite vector."""

    if len(values) != length:
        raise ValueError(
            f"{name} must contain exactly {length} values."
        )

    result = tuple(
        float(value)
        for value in values
    )

    if not all(
        isfinite(value)
        for value in result
    ):
        raise ValueError(
            f"{name} contains a non-finite value."
        )

    return result


def normalize_quaternion_xyzw(
    quaternion: Quaternion,
    *,
    maximum_norm_error: float,
) -> Quaternion:
    """Validate and normalize one XYZW quaternion."""

    x, y, z, w = _require_finite_vector(
        name="quaternion",
        values=quaternion,
        length=4,
    )

    if (
        not isfinite(maximum_norm_error)
        or maximum_norm_error <= 0.0
    ):
        raise ValueError(
            "maximum_norm_error must be finite and positive."
        )

    norm = sqrt(
        x * x
        + y * y
        + z * z
        + w * w
    )

    if norm <= 1.0e-12:
        raise ValueError(
            "Quaternion norm is too small."
        )

    norm_error = abs(
        norm - 1.0
    )

    if norm_error > maximum_norm_error:
        raise ValueError(
            "Quaternion norm error exceeds limit: "
            f"error={norm_error:.12f} "
            f"limit={maximum_norm_error:.12f}."
        )

    result = (
        x / norm,
        y / norm,
        z / norm,
        w / norm,
    )

    if result[3] < 0.0:
        result = tuple(
            -value
            for value in result
        )

    return result  # type: ignore[return-value]


def rotation_matrix_from_quaternion_xyzw(
    quaternion: Quaternion,
) -> Matrix3:
    """Return the active rotation matrix for one unit quaternion."""

    x, y, z, w = quaternion

    return (
        (
            1.0 - 2.0 * (y * y + z * z),
            2.0 * (x * y - z * w),
            2.0 * (x * z + y * w),
        ),
        (
            2.0 * (x * y + z * w),
            1.0 - 2.0 * (x * x + z * z),
            2.0 * (y * z - x * w),
        ),
        (
            2.0 * (x * z - y * w),
            2.0 * (y * z + x * w),
            1.0 - 2.0 * (x * x + y * y),
        ),
    )


def matrix3_vector(
    matrix: Matrix3,
    vector: Vector3,
) -> Vector3:
    """Multiply a 3×3 matrix by a three-dimensional vector."""

    return tuple(
        sum(
            matrix[row][column]
            * vector[column]
            for column in range(3)
        )
        for row in range(3)
    )  # type: ignore[return-value]


def matrix3_multiply(
    first: Matrix3,
    second: Matrix3,
) -> Matrix3:
    """Multiply two 3×3 matrices."""

    return tuple(
        tuple(
            sum(
                first[row][index]
                * second[index][column]
                for index in range(3)
            )
            for column in range(3)
        )
        for row in range(3)
    )  # type: ignore[return-value]


def cross_product(
    first: Vector3,
    second: Vector3,
) -> Vector3:
    """Return the three-dimensional cross product."""

    return (
        first[1] * second[2]
        - first[2] * second[1],

        first[2] * second[0]
        - first[0] * second[2],

        first[0] * second[1]
        - first[1] * second[0],
    )


def skew_matrix(
    vector: Vector3,
) -> Matrix3:
    """Return the matrix satisfying S(v)w = v × w."""

    x, y, z = vector

    return (
        (0.0, -z, y),
        (z, 0.0, -x),
        (-y, x, 0.0),
    )


def transform_twist_covariance(
    *,
    pelvis_twist_covariance: Sequence[float],
    rotation_base_from_pelvis: Matrix3,
    pelvis_position_in_base_m: Vector3,
) -> list[float]:
    """Transform pelvis-origin covariance to the base origin.

    Input ordering:

        [vx, vy, vz, wx, wy, wz]

    Transformation:

        v_base = R v_pelvis + S(p) R omega_pelvis
        w_base = R omega_pelvis
    """

    covariance_values = _require_finite_vector(
        name="pelvis_twist_covariance",
        values=pelvis_twist_covariance,
        length=36,
    )

    covariance = [
        [
            covariance_values[
                row * 6 + column
            ]
            for column in range(6)
        ]
        for row in range(6)
    ]

    skew_times_rotation = matrix3_multiply(
        skew_matrix(
            pelvis_position_in_base_m
        ),
        rotation_base_from_pelvis,
    )

    jacobian = [
        [0.0] * 6
        for _ in range(6)
    ]

    for row in range(3):
        for column in range(3):
            jacobian[row][column] = (
                rotation_base_from_pelvis[row][column]
            )

            jacobian[row][column + 3] = (
                skew_times_rotation[row][column]
            )

            jacobian[row + 3][column + 3] = (
                rotation_base_from_pelvis[row][column]
            )

    intermediate = [
        [
            sum(
                jacobian[row][index]
                * covariance[index][column]
                for index in range(6)
            )
            for column in range(6)
        ]
        for row in range(6)
    ]

    transformed = [
        [
            sum(
                intermediate[row][index]
                * jacobian[column][index]
                for index in range(6)
            )
            for column in range(6)
        ]
        for row in range(6)
    ]

    # Remove floating-point asymmetry.
    for row in range(6):
        for column in range(row + 1, 6):
            average = 0.5 * (
                transformed[row][column]
                + transformed[column][row]
            )

            transformed[row][column] = average
            transformed[column][row] = average

    tolerance = 1.0e-12

    for index in range(6):
        diagonal = transformed[index][index]

        if diagonal < -tolerance:
            raise ValueError(
                "Transformed covariance has a negative "
                f"diagonal at index {index}: {diagonal}."
            )

        if diagonal < 0.0:
            transformed[index][index] = 0.0

    result = [
        transformed[row][column]
        for row in range(6)
        for column in range(6)
    ]

    if not all(
        isfinite(value)
        for value in result
    ):
        raise ValueError(
            "Transformed twist covariance is not finite."
        )

    return result


def build_odometry_from_floating_base_state(
    *,
    state: FloatingBaseState,
    expected_odom_frame_id: str,
    base_footprint_frame_id: str,
    maximum_quaternion_norm_error: float,
) -> Odometry:
    """Create one frame-correct nav_msgs/Odometry message."""

    if not expected_odom_frame_id.strip():
        raise ValueError(
            "expected_odom_frame_id must not be empty."
        )

    if not base_footprint_frame_id.strip():
        raise ValueError(
            "base_footprint_frame_id must not be empty."
        )

    if state.header.frame_id != expected_odom_frame_id:
        raise ValueError(
            "FloatingBaseState frame mismatch: "
            f"detected={state.header.frame_id!r} "
            f"expected={expected_odom_frame_id!r}."
        )

    if (
        state.estimator_mode
        != FloatingBaseState.MODE_READY
    ):
        raise ValueError(
            "FloatingBaseState is not MODE_READY."
        )

    if (
        state.status_code
        != FloatingBaseState.STATUS_OK
    ):
        raise ValueError(
            "FloatingBaseState status is not STATUS_OK."
        )

    if not state.complete_state_valid:
        raise ValueError(
            "FloatingBaseState is not complete."
        )

    required_validity = (
        state.orientation_valid,
        state.heading_valid,
        state.angular_velocity_valid,
        state.linear_velocity_valid,
        state.position_valid,
        state.height_valid,
        state.support_valid,
        state.timing_valid,
    )

    if not all(required_validity):
        raise ValueError(
            "One or more required FloatingBaseState "
            "component-validity flags are false."
        )

    base_pose = (
        state
        .base_footprint_pose_in_odom
        .pose
    )

    pelvis_pose = (
        state
        .pelvis_pose_in_base_footprint
        .pose
    )

    pelvis_twist = (
        state
        .pelvis_twist_in_pelvis
        .twist
    )

    base_position = _require_finite_vector(
        name="base_position",
        values=(
            base_pose.position.x,
            base_pose.position.y,
            base_pose.position.z,
        ),
        length=3,
    )

    base_orientation = normalize_quaternion_xyzw(
        (
            base_pose.orientation.x,
            base_pose.orientation.y,
            base_pose.orientation.z,
            base_pose.orientation.w,
        ),
        maximum_norm_error=(
            maximum_quaternion_norm_error
        ),
    )

    pelvis_position_in_base = _require_finite_vector(
        name="pelvis_position_in_base",
        values=(
            pelvis_pose.position.x,
            pelvis_pose.position.y,
            pelvis_pose.position.z,
        ),
        length=3,
    )

    pelvis_orientation_in_base = (
        normalize_quaternion_xyzw(
            (
                pelvis_pose.orientation.x,
                pelvis_pose.orientation.y,
                pelvis_pose.orientation.z,
                pelvis_pose.orientation.w,
            ),
            maximum_norm_error=(
                maximum_quaternion_norm_error
            ),
        )
    )

    pelvis_linear_velocity = _require_finite_vector(
        name="pelvis_linear_velocity",
        values=(
            pelvis_twist.linear.x,
            pelvis_twist.linear.y,
            pelvis_twist.linear.z,
        ),
        length=3,
    )

    pelvis_angular_velocity = _require_finite_vector(
        name="pelvis_angular_velocity",
        values=(
            pelvis_twist.angular.x,
            pelvis_twist.angular.y,
            pelvis_twist.angular.z,
        ),
        length=3,
    )

    rotation_base_from_pelvis = (
        rotation_matrix_from_quaternion_xyzw(
            pelvis_orientation_in_base
        )
    )

    pelvis_linear_velocity_in_base = (
        matrix3_vector(
            rotation_base_from_pelvis,
            pelvis_linear_velocity,
        )
    )

    angular_velocity_in_base = (
        matrix3_vector(
            rotation_base_from_pelvis,
            pelvis_angular_velocity,
        )
    )

    base_linear_velocity = tuple(
        pelvis_linear_velocity_in_base[index]
        + cross_product(
            pelvis_position_in_base,
            angular_velocity_in_base,
        )[index]
        for index in range(3)
    )

    output = Odometry()

    output.header.stamp.sec = int(
        state.header.stamp.sec
    )

    output.header.stamp.nanosec = int(
        state.header.stamp.nanosec
    )

    output.header.frame_id = (
        expected_odom_frame_id
    )

    output.child_frame_id = (
        base_footprint_frame_id
    )

    (
        output.pose.pose.position.x,
        output.pose.pose.position.y,
        output.pose.pose.position.z,
    ) = base_position

    (
        output.pose.pose.orientation.x,
        output.pose.pose.orientation.y,
        output.pose.pose.orientation.z,
        output.pose.pose.orientation.w,
    ) = base_orientation

    output.pose.covariance = list(
        _require_finite_vector(
            name="base_pose_covariance",
            values=(
                state
                .base_footprint_pose_in_odom
                .covariance
            ),
            length=36,
        )
    )

    (
        output.twist.twist.linear.x,
        output.twist.twist.linear.y,
        output.twist.twist.linear.z,
    ) = base_linear_velocity

    (
        output.twist.twist.angular.x,
        output.twist.twist.angular.y,
        output.twist.twist.angular.z,
    ) = angular_velocity_in_base

    output.twist.covariance = (
        transform_twist_covariance(
            pelvis_twist_covariance=(
                state
                .pelvis_twist_in_pelvis
                .covariance
            ),
            rotation_base_from_pelvis=(
                rotation_base_from_pelvis
            ),
            pelvis_position_in_base_m=(
                pelvis_position_in_base
            ),
        )
    )

    return output
