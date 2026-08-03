"""Pure support-constrained pelvis linear-velocity mathematics."""

from __future__ import annotations

from math import isfinite, sqrt
from typing import Tuple


Vector3 = Tuple[float, float, float]


def _validate_finite_vector3(
    *,
    name: str,
    vector: Vector3,
) -> None:
    """Require exactly three finite vector components."""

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


def _vector_norm(vector: Vector3) -> float:
    """Return a finite Euclidean three-dimensional norm."""

    magnitude = sqrt(
        sum(
            component * component
            for component in vector
        )
    )

    if not isfinite(magnitude):
        raise ValueError(
            "Calculated vector magnitude is not finite."
        )

    return magnitude


def estimate_filtered_linear_velocity(
    *,
    previous_position_m: Vector3,
    current_position_m: Vector3,
    dt_sec: float,
    previous_filtered_velocity_mps: Vector3,
    filter_alpha: float,
    maximum_raw_speed_mps: float,
    maximum_acceleration_mps2: float,
) -> Tuple[
    Vector3,
    Vector3,
    float,
]:
    """Estimate filtered and acceleration-limited pelvis velocity.

    Processing order:

        1. finite-difference raw velocity;
        2. maximum raw-speed rejection;
        3. fixed-alpha low-pass filtering;
        4. vector acceleration limiting.

    Returns:

        raw_velocity_mps
        accepted_velocity_mps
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

    if (
        not isfinite(maximum_acceleration_mps2)
        or maximum_acceleration_mps2 <= 0.0
    ):
        raise ValueError(
            "Maximum acceleration must be finite and positive."
        )

    raw_velocity_mps: Vector3 = tuple(
        (
            current_position_m[index]
            - previous_position_m[index]
        )
        / dt_sec
        for index in range(3)
    )

    raw_speed_mps = _vector_norm(
        raw_velocity_mps
    )

    if raw_speed_mps > maximum_raw_speed_mps:
        raise ValueError(
            "Raw pelvis linear speed exceeds the "
            "configured limit: "
            f"speed={raw_speed_mps:.6f} m/s "
            f"limit={maximum_raw_speed_mps:.6f} m/s."
        )

    filtered_candidate_mps: Vector3 = tuple(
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

    _validate_finite_vector3(
        name="filtered_candidate_mps",
        vector=filtered_candidate_mps,
    )

    velocity_increment_mps: Vector3 = tuple(
        (
            filtered_candidate_mps[index]
            - previous_filtered_velocity_mps[index]
        )
        for index in range(3)
    )

    increment_magnitude_mps = _vector_norm(
        velocity_increment_mps
    )

    maximum_increment_mps = (
        maximum_acceleration_mps2
        * dt_sec
    )

    if increment_magnitude_mps > maximum_increment_mps:
        scale = (
            maximum_increment_mps
            / increment_magnitude_mps
        )

        accepted_velocity_mps: Vector3 = tuple(
            (
                previous_filtered_velocity_mps[index]
                + velocity_increment_mps[index] * scale
            )
            for index in range(3)
        )

    else:
        accepted_velocity_mps = (
            filtered_candidate_mps
        )

    _validate_finite_vector3(
        name="accepted_velocity_mps",
        vector=accepted_velocity_mps,
    )

    accepted_increment_mps: Vector3 = tuple(
        (
            accepted_velocity_mps[index]
            - previous_filtered_velocity_mps[index]
        )
        for index in range(3)
    )

    accepted_increment_magnitude_mps = _vector_norm(
        accepted_increment_mps
    )

    tolerance = max(
        1.0e-12,
        maximum_increment_mps * 1.0e-12,
    )

    if (
        accepted_increment_magnitude_mps
        > maximum_increment_mps + tolerance
    ):
        raise RuntimeError(
            "Internal acceleration limiter failure: "
            f"accepted_increment="
            f"{accepted_increment_magnitude_mps:.12f} m/s "
            f"maximum_increment="
            f"{maximum_increment_mps:.12f} m/s."
        )

    return (
        raw_velocity_mps,
        accepted_velocity_mps,
        raw_speed_mps,
    )
