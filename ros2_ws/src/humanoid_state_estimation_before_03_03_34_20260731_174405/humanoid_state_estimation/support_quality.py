"""Pure fixed-double-support quality mathematics."""

from __future__ import annotations

from math import isfinite, sqrt
from typing import Tuple

from humanoid_state_estimation.kinematics import (
    Matrix4,
    invert_rigid_transform,
    maximum_matrix4_error,
    multiply_matrix4,
    rigid_transform_translation,
    validate_rigid_transform,
)


Vector3 = Tuple[float, float, float]


def vector3_distance(
    first: Vector3,
    second: Vector3,
) -> float:
    """Return the Euclidean distance between two 3D points."""

    if len(first) != 3 or len(second) != 3:
        raise ValueError(
            "Both vectors must contain exactly three values."
        )

    values = tuple(
        float(first[index]) - float(second[index])
        for index in range(3)
    )

    if not all(
        isfinite(value)
        for value in values
    ):
        raise ValueError(
            "Vector difference contains a non-finite value."
        )

    return sqrt(
        sum(
            value * value
            for value in values
        )
    )


def evaluate_fixed_double_support_quality(
    *,
    odom_to_selected_support_anchor: Matrix4,
    odom_to_opposite_support_anchor: Matrix4,
    odom_to_pelvis_selected: Matrix4,
    pelvis_to_selected_support: Matrix4,
    pelvis_to_opposite_support: Matrix4,
    maximum_anchor_matrix_error: float,
    maximum_bilateral_disagreement_m: float,
) -> Tuple[
    float,
    float,
    float,
    Vector3,
]:
    """Evaluate selected-anchor closure and bilateral consistency.

    Returns:
        selected_anchor_matrix_error
        bilateral_pelvis_disagreement_m
        quality_score
        opposite_anchor_pelvis_position_odom_m
    """

    transforms = (
        odom_to_selected_support_anchor,
        odom_to_opposite_support_anchor,
        odom_to_pelvis_selected,
        pelvis_to_selected_support,
        pelvis_to_opposite_support,
    )

    for transform in transforms:
        validate_rigid_transform(transform)

    if (
        not isfinite(maximum_anchor_matrix_error)
        or maximum_anchor_matrix_error <= 0.0
    ):
        raise ValueError(
            "Maximum anchor matrix error must be "
            "finite and positive."
        )

    if (
        not isfinite(maximum_bilateral_disagreement_m)
        or maximum_bilateral_disagreement_m <= 0.0
    ):
        raise ValueError(
            "Maximum bilateral disagreement must be "
            "finite and positive."
        )

    predicted_selected_anchor = multiply_matrix4(
        odom_to_pelvis_selected,
        pelvis_to_selected_support,
    )

    selected_anchor_matrix_error = (
        maximum_matrix4_error(
            predicted_selected_anchor,
            odom_to_selected_support_anchor,
        )
    )

    opposite_support_to_pelvis = invert_rigid_transform(
        pelvis_to_opposite_support
    )

    odom_to_pelvis_opposite = multiply_matrix4(
        odom_to_opposite_support_anchor,
        opposite_support_to_pelvis,
    )

    selected_position = rigid_transform_translation(
        odom_to_pelvis_selected
    )

    opposite_position = rigid_transform_translation(
        odom_to_pelvis_opposite
    )

    bilateral_pelvis_disagreement_m = vector3_distance(
        selected_position,
        opposite_position,
    )

    normalized_anchor_error = min(
        selected_anchor_matrix_error
        / maximum_anchor_matrix_error,
        1.0,
    )

    normalized_bilateral_error = min(
        bilateral_pelvis_disagreement_m
        / maximum_bilateral_disagreement_m,
        1.0,
    )

    quality_score = max(
        0.0,
        1.0
        - max(
            normalized_anchor_error,
            normalized_bilateral_error,
        ),
    )

    return (
        selected_anchor_matrix_error,
        bilateral_pelvis_disagreement_m,
        quality_score,
        opposite_position,
    )
