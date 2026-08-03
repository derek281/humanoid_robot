"""Pure nav_msgs/Odometry to dynamic TF conversion."""

from __future__ import annotations

from math import isfinite, sqrt
from typing import Sequence, Tuple

from geometry_msgs.msg import TransformStamped
from nav_msgs.msg import Odometry


Vector3 = Tuple[float, float, float]
Quaternion = Tuple[float, float, float, float]


def _require_finite_vector(
    *,
    name: str,
    values: Sequence[float],
    expected_length: int,
) -> Tuple[float, ...]:
    """Validate a fixed-size finite vector."""

    if len(values) != expected_length:
        raise ValueError(
            f"{name} must contain exactly "
            f"{expected_length} values."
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
    """Validate and normalize an XYZW quaternion."""

    if (
        not isfinite(maximum_norm_error)
        or maximum_norm_error <= 0.0
    ):
        raise ValueError(
            "maximum_norm_error must be finite "
            "and positive."
        )

    x, y, z, w = _require_finite_vector(
        name="odometry quaternion",
        values=quaternion,
        expected_length=4,
    )

    norm = sqrt(
        x * x
        + y * y
        + z * z
        + w * w
    )

    if norm <= 1.0e-12:
        raise ValueError(
            "Odometry quaternion norm is too small."
        )

    norm_error = abs(
        norm - 1.0
    )

    if norm_error > maximum_norm_error:
        raise ValueError(
            "Odometry quaternion norm error "
            "exceeds limit: "
            f"error={norm_error:.12f} "
            f"limit={maximum_norm_error:.12f}."
        )

    normalized = (
        x / norm,
        y / norm,
        z / norm,
        w / norm,
    )

    # Use a deterministic quaternion hemisphere.
    if normalized[3] < 0.0:
        normalized = tuple(
            -value
            for value in normalized
        )

    return normalized  # type: ignore[return-value]


def odometry_stamp_ns(
    message: Odometry,
) -> int:
    """Return a validated nonnegative odometry timestamp."""

    seconds = int(
        message.header.stamp.sec
    )

    nanoseconds = int(
        message.header.stamp.nanosec
    )

    if seconds < 0:
        raise ValueError(
            "Odometry timestamp seconds are negative."
        )

    if (
        nanoseconds < 0
        or nanoseconds >= 1_000_000_000
    ):
        raise ValueError(
            "Odometry timestamp nanoseconds are invalid."
        )

    return (
        seconds * 1_000_000_000
        + nanoseconds
    )


def build_odom_to_base_footprint_transform(
    *,
    odometry: Odometry,
    expected_odom_frame_id: str,
    expected_base_footprint_frame_id: str,
    maximum_quaternion_norm_error: float,
) -> TransformStamped:
    """Build one dynamic odom-to-base_footprint transform."""

    if not expected_odom_frame_id.strip():
        raise ValueError(
            "expected_odom_frame_id must not be empty."
        )

    if not expected_base_footprint_frame_id.strip():
        raise ValueError(
            "expected_base_footprint_frame_id "
            "must not be empty."
        )

    if (
        odometry.header.frame_id
        != expected_odom_frame_id
    ):
        raise ValueError(
            "Odometry parent-frame mismatch: "
            f"detected={odometry.header.frame_id!r} "
            f"expected={expected_odom_frame_id!r}."
        )

    if (
        odometry.child_frame_id
        != expected_base_footprint_frame_id
    ):
        raise ValueError(
            "Odometry child-frame mismatch: "
            f"detected={odometry.child_frame_id!r} "
            f"expected="
            f"{expected_base_footprint_frame_id!r}."
        )

    odometry_stamp_ns(
        odometry
    )

    position = _require_finite_vector(
        name="odometry position",
        values=(
            odometry.pose.pose.position.x,
            odometry.pose.pose.position.y,
            odometry.pose.pose.position.z,
        ),
        expected_length=3,
    )

    orientation = normalize_quaternion_xyzw(
        (
            odometry.pose.pose.orientation.x,
            odometry.pose.pose.orientation.y,
            odometry.pose.pose.orientation.z,
            odometry.pose.pose.orientation.w,
        ),
        maximum_norm_error=(
            maximum_quaternion_norm_error
        ),
    )

    transform = TransformStamped()

    transform.header.stamp.sec = int(
        odometry.header.stamp.sec
    )

    transform.header.stamp.nanosec = int(
        odometry.header.stamp.nanosec
    )

    transform.header.frame_id = (
        expected_odom_frame_id
    )

    transform.child_frame_id = (
        expected_base_footprint_frame_id
    )

    (
        transform.transform.translation.x,
        transform.transform.translation.y,
        transform.transform.translation.z,
    ) = position

    (
        transform.transform.rotation.x,
        transform.transform.rotation.y,
        transform.transform.rotation.z,
        transform.transform.rotation.w,
    ) = orientation

    return transform
