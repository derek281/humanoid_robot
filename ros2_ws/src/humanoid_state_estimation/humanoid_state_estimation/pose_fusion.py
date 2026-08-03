"""Pure pelvis orientation and support-translation fusion."""

from __future__ import annotations

from dataclasses import dataclass
from math import acos, isfinite, sqrt
from typing import Optional, Tuple


Vector3 = Tuple[float, float, float]
Quaternion = Tuple[float, float, float, float]

Matrix4 = Tuple[
    Tuple[float, float, float, float],
    Tuple[float, float, float, float],
    Tuple[float, float, float, float],
    Tuple[float, float, float, float],
]


@dataclass(frozen=True)
class PoseFusionResult:
    """One fused odom-to-pelvis rigid pose."""

    transform: Matrix4
    position_odom_m: Vector3
    orientation_odom_xyzw: Quaternion

    quaternion_input_norm: float
    quaternion_normalization_correction: float
    orientation_step_rad: float


def normalize_quaternion_xyzw(
    quaternion: Quaternion,
) -> Tuple[Quaternion, float, float]:
    """Normalize one finite nonzero quaternion."""

    if len(quaternion) != 4:
        raise ValueError(
            "Quaternion must contain exactly four components."
        )

    values = tuple(
        float(value)
        for value in quaternion
    )

    if not all(isfinite(value) for value in values):
        raise ValueError(
            "Quaternion contains a non-finite component."
        )

    norm = sqrt(
        sum(value * value for value in values)
    )

    if norm <= 1.0e-12:
        raise ValueError(
            "Quaternion norm is too small."
        )

    normalized = tuple(
        value / norm
        for value in values
    )

    return (
        normalized,  # type: ignore[return-value]
        norm,
        abs(norm - 1.0),
    )


def quaternion_dot(
    first: Quaternion,
    second: Quaternion,
) -> float:
    """Return the four-dimensional quaternion dot product."""

    return sum(
        first[index] * second[index]
        for index in range(4)
    )


def hemisphere_align_quaternion(
    *,
    quaternion: Quaternion,
    reference: Optional[Quaternion],
) -> Quaternion:
    """Choose the quaternion sign closest to the reference."""

    if reference is None:
        return quaternion

    if quaternion_dot(quaternion, reference) < 0.0:
        return tuple(
            -value
            for value in quaternion
        )  # type: ignore[return-value]

    return quaternion


def quaternion_angular_distance_rad(
    first: Quaternion,
    second: Quaternion,
) -> float:
    """Return the shortest physical rotation between quaternions."""

    dot = abs(
        quaternion_dot(
            first,
            second,
        )
    )

    dot = max(
        -1.0,
        min(1.0, dot),
    )

    return 2.0 * acos(dot)


def quaternion_to_rotation_matrix3(
    quaternion: Quaternion,
) -> Tuple[
    Tuple[float, float, float],
    Tuple[float, float, float],
    Tuple[float, float, float],
]:
    """Convert a normalized XYZW quaternion to a rotation matrix."""

    x, y, z, w = quaternion

    xx = x * x
    yy = y * y
    zz = z * z

    xy = x * y
    xz = x * z
    yz = y * z

    wx = w * x
    wy = w * y
    wz = w * z

    return (
        (
            1.0 - 2.0 * (yy + zz),
            2.0 * (xy - wz),
            2.0 * (xz + wy),
        ),
        (
            2.0 * (xy + wz),
            1.0 - 2.0 * (xx + zz),
            2.0 * (yz - wx),
        ),
        (
            2.0 * (xz - wy),
            2.0 * (yz + wx),
            1.0 - 2.0 * (xx + yy),
        ),
    )


def fuse_support_translation_and_orientation(
    *,
    support_position_odom_m: Vector3,
    propagated_orientation_odom_xyzw: Quaternion,
    previous_orientation_odom_xyzw: Optional[Quaternion],
    maximum_orientation_step_rad: float,
) -> PoseFusionResult:
    """Compose one complete odom-to-pelvis transform."""

    if not (
        isfinite(maximum_orientation_step_rad)
        and 0.0 < maximum_orientation_step_rad <= 3.141592653589793
    ):
        raise ValueError(
            "Maximum orientation step must be in (0, pi]."
        )

    position = tuple(
        float(value)
        for value in support_position_odom_m
    )

    if len(position) != 3:
        raise ValueError(
            "Support position must contain three components."
        )

    if not all(isfinite(value) for value in position):
        raise ValueError(
            "Support-derived pelvis position is not finite."
        )

    (
        orientation,
        quaternion_input_norm,
        quaternion_correction,
    ) = normalize_quaternion_xyzw(
        propagated_orientation_odom_xyzw
    )

    previous = None

    if previous_orientation_odom_xyzw is not None:
        previous, _, _ = normalize_quaternion_xyzw(
            previous_orientation_odom_xyzw
        )

    orientation = hemisphere_align_quaternion(
        quaternion=orientation,
        reference=previous,
    )

    orientation_step_rad = 0.0

    if previous is not None:
        orientation_step_rad = (
            quaternion_angular_distance_rad(
                previous,
                orientation,
            )
        )

        if orientation_step_rad > maximum_orientation_step_rad:
            raise ValueError(
                "Fused pelvis orientation step exceeds limit: "
                f"step={orientation_step_rad:.9f} rad "
                f"limit={maximum_orientation_step_rad:.9f} rad."
            )

    rotation = quaternion_to_rotation_matrix3(
        orientation
    )

    x, y, z = position

    transform: Matrix4 = (
        (
            rotation[0][0],
            rotation[0][1],
            rotation[0][2],
            x,
        ),
        (
            rotation[1][0],
            rotation[1][1],
            rotation[1][2],
            y,
        ),
        (
            rotation[2][0],
            rotation[2][1],
            rotation[2][2],
            z,
        ),
        (
            0.0,
            0.0,
            0.0,
            1.0,
        ),
    )

    return PoseFusionResult(
        transform=transform,
        position_odom_m=position,  # type: ignore[arg-type]
        orientation_odom_xyzw=orientation,
        quaternion_input_norm=quaternion_input_norm,
        quaternion_normalization_correction=(
            quaternion_correction
        ),
        orientation_step_rad=orientation_step_rad,
    )
