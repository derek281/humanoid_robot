"""Pure support-constrained linear-velocity mathematics."""

from __future__ import annotations

from math import isfinite, sqrt
from typing import Tuple


Vector3 = Tuple[float, float, float]


def _validate_finite_vector3(
    *,
    name: str,
    vector: Vector3,
) -> None:
    """Require exactly three finite components."""

    if len(vector) != 3:
        raise ValueError(
            f"{name} must contain exactly three values."
        )

    if not all(
        isfinite(value)
        for value in vector
    ):
        raise ValueError(
            f"{name} contains a non-finite value."
        )


def estimate_filtered_linear_velocity(
    *,
    previous_position_m: Vector3,
    current_position_m: Vector3,
    dt_sec: float,
    previous_filtered_velocity_mps: Vector3,
    filter_alpha: float,
    maximum_raw_speed_mps: float,
) -> Tuple[
    Vector3,
    Vector3,
    float,
]:
    """Calculate raw and filtered finite-difference velocity.

    Returns:
        raw_velocity_mps
        filtered_velocity_mps
        raw_speed_mps
    """

    _validate_finite_vector3(
        name="previous_position_m",
        vector=previous_position_m,
    )

    _validate_finite_vector3(
        name="current_position_m",
        vector=current_position_m,
    )

    _validate_finite_vector3(
        name="previous_filtered_velocity_mps",
        vector=previous_filtered_velocity_mps,
    )

    if (
        not isfinite(dt_sec)
        or dt_sec <= 0.0
    ):
        raise ValueError(
            "Velocity derivative interval must be "
            "finite and positive."
        )

    if not (
        isfinite(filter_alpha)
        and 0.0 < filter_alpha <= 1.0
    ):
        raise ValueError(
            "Velocity filter alpha must lie in (0, 1]."
        )

    if (
        not isfinite(maximum_raw_speed_mps)
        or maximum_raw_speed_mps <= 0.0
    ):
        raise ValueError(
            "Maximum raw speed must be finite and positive."
        )

    raw_velocity_mps: Vector3 = tuple(
        (
            current_position_m[index]
            - previous_position_m[index]
        )
        / dt_sec
        for index in range(3)
    )

    raw_speed_mps = sqrt(
        sum(
            component * component
            for component in raw_velocity_mps
        )
    )

    if not isfinite(raw_speed_mps):
        raise ValueError(
            "Calculated pelvis speed is not finite."
        )

    if raw_speed_mps > maximum_raw_speed_mps:
        raise ValueError(
            "Raw pelvis linear speed exceeds the "
            "configured limit: "
            f"speed={raw_speed_mps:.6f} m/s "
            f"limit={maximum_raw_speed_mps:.6f} m/s."
        )

    filtered_velocity_mps: Vector3 = tuple(
        (
            filter_alpha
            * raw_velocity_mps[index]
        )
        + (
            (1.0 - filter_alpha)
            * previous_filtered_velocity_mps[index]
        )
        for index in range(3)
    )

    if not all(
        isfinite(value)
        for value in filtered_velocity_mps
    ):
        raise ValueError(
            "Filtered pelvis velocity is not finite."
        )

    return (
        raw_velocity_mps,
        filtered_velocity_mps,
        raw_speed_mps,
    )
