"""Pure FloatingBaseState to base_footprint-to-pelvis TF conversion."""

from __future__ import annotations

from math import isfinite, sqrt
from typing import Sequence, Tuple

from geometry_msgs.msg import TransformStamped
from humanoid_control_msgs.msg import FloatingBaseState


Quaternion = Tuple[float, float, float, float]


def _require_finite_vector(
    *,
    name: str,
    values: Sequence[float],
    expected_length: int,
) -> Tuple[float, ...]:
    """Validate one fixed-size finite vector."""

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
        name="pelvis quaternion",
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
            "Pelvis quaternion norm is too small."
        )

    norm_error = abs(
        norm - 1.0
    )

    if norm_error > maximum_norm_error:
        raise ValueError(
            "Pelvis quaternion norm error "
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

    if normalized[3] < 0.0:
        normalized = tuple(
            -value
            for value in normalized
        )

    return normalized  # type: ignore[return-value]


def floating_base_stamp_ns(
    state: FloatingBaseState,
) -> int:
    """Return a validated source timestamp."""

    seconds = int(
        state.header.stamp.sec
    )

    nanoseconds = int(
        state.header.stamp.nanosec
    )

    if seconds < 0:
        raise ValueError(
            "FloatingBaseState timestamp seconds "
            "are negative."
        )

    if (
        nanoseconds < 0
        or nanoseconds >= 1_000_000_000
    ):
        raise ValueError(
            "FloatingBaseState timestamp nanoseconds "
            "are invalid."
        )

    return (
        seconds * 1_000_000_000
        + nanoseconds
    )


def build_base_footprint_to_pelvis_transform(
    *,
    state: FloatingBaseState,
    expected_odom_frame_id: str,
    base_footprint_frame_id: str,
    pelvis_frame_id: str,
    maximum_quaternion_norm_error: float,
) -> TransformStamped:
    """Build one canonical base_footprint-to-pelvis transform."""

    for name, value in (
        (
            "expected_odom_frame_id",
            expected_odom_frame_id,
        ),
        (
            "base_footprint_frame_id",
            base_footprint_frame_id,
        ),
        (
            "pelvis_frame_id",
            pelvis_frame_id,
        ),
    ):
        if not value.strip():
            raise ValueError(
                f"{name} must not be empty."
            )

    if (
        base_footprint_frame_id
        == pelvis_frame_id
    ):
        raise ValueError(
            "Parent and child TF frames must differ."
        )

    if (
        state.header.frame_id
        != expected_odom_frame_id
    ):
        raise ValueError(
            "FloatingBaseState root-frame mismatch: "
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
        state.position_valid,
        state.height_valid,
        state.timing_valid,
    )

    if not all(required_validity):
        raise ValueError(
            "Required pelvis-pose validity field "
            "is false."
        )

    floating_base_stamp_ns(
        state
    )

    pelvis_pose = (
        state
        .pelvis_pose_in_base_footprint
        .pose
    )

    translation = _require_finite_vector(
        name="pelvis translation",
        values=(
            pelvis_pose.position.x,
            pelvis_pose.position.y,
            pelvis_pose.position.z,
        ),
        expected_length=3,
    )

    orientation = normalize_quaternion_xyzw(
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

    transform = TransformStamped()

    transform.header.stamp.sec = int(
        state.header.stamp.sec
    )

    transform.header.stamp.nanosec = int(
        state.header.stamp.nanosec
    )

    transform.header.frame_id = (
        base_footprint_frame_id
    )

    transform.child_frame_id = (
        pelvis_frame_id
    )

    (
        transform.transform.translation.x,
        transform.transform.translation.y,
        transform.transform.translation.z,
    ) = translation

    (
        transform.transform.rotation.x,
        transform.transform.rotation.y,
        transform.transform.rotation.z,
        transform.transform.rotation.w,
    ) = orientation

    return transform
