"""Rigid-transform mathematics and serial-chain forward kinematics."""

from __future__ import annotations

from math import cos, isfinite, sin, sqrt
from typing import Tuple

from humanoid_state_estimation.robot_model_contract import (
    RobotModelContract,
)


Vector3 = Tuple[float, float, float]
QuaternionXYZW = Tuple[float, float, float, float]

Matrix4 = Tuple[
    Tuple[float, float, float, float],
    Tuple[float, float, float, float],
    Tuple[float, float, float, float],
    Tuple[float, float, float, float],
]


RIGID_TOLERANCE = 1.0e-9


__all__ = [
    "Matrix4",
    "axis_angle_rotation_matrix",
    "forward_kinematics_for_joint_path",
    "invert_rigid_transform",
    "maximum_matrix4_error",
    "rotation_matrix_from_quaternion_xyzw",
    "transform_from_translation_quaternion_xyzw",
    "identity_matrix4",
    "joint_motion_transform",
    "joint_parent_to_child_transform",
    "multiply_matrix4",
    "rigid_transform_quaternion_xyzw",
    "rigid_transform_translation",
    "rotation_matrix_from_rpy",
    "transform_from_xyz_rpy",
    "translation_matrix",
    "validate_rigid_transform",
]


def identity_matrix4() -> Matrix4:
    """Return a 4x4 identity transform."""

    return (
        (1.0, 0.0, 0.0, 0.0),
        (0.0, 1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    )


def multiply_matrix4(
    left: Matrix4,
    right: Matrix4,
) -> Matrix4:
    """Multiply two 4x4 matrices."""

    result = []

    for row in range(4):
        result_row = []

        for column in range(4):
            value = sum(
                left[row][index] * right[index][column]
                for index in range(4)
            )

            result_row.append(value)

        result.append(tuple(result_row))

    return tuple(result)  # type: ignore[return-value]


def translation_matrix(
    translation_xyz: Vector3,
) -> Matrix4:
    """Create a pure-translation homogeneous transform."""

    x, y, z = translation_xyz

    if not all(isfinite(value) for value in translation_xyz):
        raise ValueError(
            "Translation contains a non-finite value."
        )

    return (
        (1.0, 0.0, 0.0, x),
        (0.0, 1.0, 0.0, y),
        (0.0, 0.0, 1.0, z),
        (0.0, 0.0, 0.0, 1.0),
    )


def rotation_matrix_from_rpy(
    rotation_rpy: Vector3,
) -> Matrix4:
    """Create a URDF fixed-axis RPY rotation.

    URDF convention:
        R = Rz(yaw) * Ry(pitch) * Rx(roll)
    """

    if not all(isfinite(value) for value in rotation_rpy):
        raise ValueError(
            "RPY rotation contains a non-finite value."
        )

    roll, pitch, yaw = rotation_rpy

    cr = cos(roll)
    sr = sin(roll)

    cp = cos(pitch)
    sp = sin(pitch)

    cy = cos(yaw)
    sy = sin(yaw)

    return (
        (
            cy * cp,
            cy * sp * sr - sy * cr,
            cy * sp * cr + sy * sr,
            0.0,
        ),
        (
            sy * cp,
            sy * sp * sr + cy * cr,
            sy * sp * cr - cy * sr,
            0.0,
        ),
        (
            -sp,
            cp * sr,
            cp * cr,
            0.0,
        ),
        (0.0, 0.0, 0.0, 1.0),
    )


def transform_from_xyz_rpy(
    translation_xyz: Vector3,
    rotation_rpy: Vector3,
) -> Matrix4:
    """Create a rigid transform from URDF xyz and rpy."""

    transform = multiply_matrix4(
        translation_matrix(translation_xyz),
        rotation_matrix_from_rpy(rotation_rpy),
    )

    validate_rigid_transform(transform)

    return transform


def axis_angle_rotation_matrix(
    axis_xyz: Vector3,
    angle_rad: float,
) -> Matrix4:
    """Create a rotation around a finite nonzero axis."""

    if not isfinite(angle_rad):
        raise ValueError(
            "Axis-angle rotation angle is not finite."
        )

    ax, ay, az = axis_xyz

    axis_norm = sqrt(
        ax * ax
        + ay * ay
        + az * az
    )

    if (
        not isfinite(axis_norm)
        or axis_norm <= 1.0e-12
    ):
        raise ValueError(
            "Axis-angle rotation requires a finite "
            "nonzero axis."
        )

    ax /= axis_norm
    ay /= axis_norm
    az /= axis_norm

    cosine = cos(angle_rad)
    sine = sin(angle_rad)
    one_minus_cosine = 1.0 - cosine

    transform: Matrix4 = (
        (
            cosine + ax * ax * one_minus_cosine,
            ax * ay * one_minus_cosine - az * sine,
            ax * az * one_minus_cosine + ay * sine,
            0.0,
        ),
        (
            ay * ax * one_minus_cosine + az * sine,
            cosine + ay * ay * one_minus_cosine,
            ay * az * one_minus_cosine - ax * sine,
            0.0,
        ),
        (
            az * ax * one_minus_cosine - ay * sine,
            az * ay * one_minus_cosine + ax * sine,
            cosine + az * az * one_minus_cosine,
            0.0,
        ),
        (0.0, 0.0, 0.0, 1.0),
    )

    validate_rigid_transform(transform)

    return transform


def joint_motion_transform(
    *,
    joint_name: str,
    joint_type: str,
    axis_xyz: Vector3,
    joint_position: float,
) -> Matrix4:
    """Create the joint-variable portion of a URDF transform."""

    if not isfinite(joint_position):
        raise ValueError(
            f"Joint {joint_name!r} position is not finite."
        )

    if joint_type == "fixed":
        return identity_matrix4()

    if joint_type in {
        "revolute",
        "continuous",
    }:
        return axis_angle_rotation_matrix(
            axis_xyz,
            joint_position,
        )

    if joint_type == "prismatic":
        return translation_matrix(
            (
                axis_xyz[0] * joint_position,
                axis_xyz[1] * joint_position,
                axis_xyz[2] * joint_position,
            )
        )

    raise ValueError(
        f"Joint {joint_name!r} has unsupported "
        f"forward-kinematics type {joint_type!r}."
    )


def joint_parent_to_child_transform(
    *,
    contract: RobotModelContract,
    joint_name: str,
    joint_position_by_name: dict[str, float],
) -> Matrix4:
    """Evaluate one complete URDF parent-to-child transform."""

    if joint_name not in contract.joint_type_by_name:
        raise ValueError(
            f"Joint {joint_name!r} is absent from "
            "the robot model."
        )

    joint_type = contract.joint_type_by_name[
        joint_name
    ]

    origin_transform = transform_from_xyz_rpy(
        contract.joint_origin_xyz_by_name[
            joint_name
        ],
        contract.joint_origin_rpy_by_name[
            joint_name
        ],
    )

    if joint_type == "fixed":
        joint_position = 0.0

    else:
        if joint_name not in joint_position_by_name:
            raise ValueError(
                f"Joint position is unavailable for "
                f"{joint_name!r}."
            )

        joint_position = float(
            joint_position_by_name[joint_name]
        )

    motion_transform = joint_motion_transform(
        joint_name=joint_name,
        joint_type=joint_type,
        axis_xyz=contract.joint_axis_xyz_by_name[
            joint_name
        ],
        joint_position=joint_position,
    )

    transform = multiply_matrix4(
        origin_transform,
        motion_transform,
    )

    validate_rigid_transform(transform)

    return transform


def forward_kinematics_for_joint_path(
    *,
    contract: RobotModelContract,
    joint_path: Tuple[str, ...],
    joint_position_by_name: dict[str, float],
) -> Matrix4:
    """Evaluate one serial URDF joint path."""

    transform = identity_matrix4()

    for joint_name in joint_path:
        joint_transform = (
            joint_parent_to_child_transform(
                contract=contract,
                joint_name=joint_name,
                joint_position_by_name=(
                    joint_position_by_name
                ),
            )
        )

        transform = multiply_matrix4(
            transform,
            joint_transform,
        )

    validate_rigid_transform(transform)

    return transform


def rigid_transform_translation(
    transform: Matrix4,
) -> Vector3:
    """Extract translation from a rigid transform."""

    validate_rigid_transform(transform)

    return (
        transform[0][3],
        transform[1][3],
        transform[2][3],
    )


def rigid_transform_quaternion_xyzw(
    transform: Matrix4,
) -> QuaternionXYZW:
    """Extract a normalized x,y,z,w quaternion."""

    validate_rigid_transform(transform)

    r00 = transform[0][0]
    r01 = transform[0][1]
    r02 = transform[0][2]

    r10 = transform[1][0]
    r11 = transform[1][1]
    r12 = transform[1][2]

    r20 = transform[2][0]
    r21 = transform[2][1]
    r22 = transform[2][2]

    trace = r00 + r11 + r22

    if trace > 0.0:
        scale = sqrt(trace + 1.0) * 2.0

        qw = 0.25 * scale
        qx = (r21 - r12) / scale
        qy = (r02 - r20) / scale
        qz = (r10 - r01) / scale

    elif r00 > r11 and r00 > r22:
        scale = sqrt(
            1.0 + r00 - r11 - r22
        ) * 2.0

        qw = (r21 - r12) / scale
        qx = 0.25 * scale
        qy = (r01 + r10) / scale
        qz = (r02 + r20) / scale

    elif r11 > r22:
        scale = sqrt(
            1.0 + r11 - r00 - r22
        ) * 2.0

        qw = (r02 - r20) / scale
        qx = (r01 + r10) / scale
        qy = 0.25 * scale
        qz = (r12 + r21) / scale

    else:
        scale = sqrt(
            1.0 + r22 - r00 - r11
        ) * 2.0

        qw = (r10 - r01) / scale
        qx = (r02 + r20) / scale
        qy = (r12 + r21) / scale
        qz = 0.25 * scale

    norm = sqrt(
        qx * qx
        + qy * qy
        + qz * qz
        + qw * qw
    )

    if (
        not isfinite(norm)
        or norm <= 1.0e-12
    ):
        raise ValueError(
            "Rigid-transform quaternion normalization failed."
        )

    return (
        qx / norm,
        qy / norm,
        qz / norm,
        qw / norm,
    )


def validate_rigid_transform(
    transform: Matrix4,
    *,
    tolerance: float = RIGID_TOLERANCE,
) -> None:
    """Validate finite homogeneous and orthonormal structure."""

    if len(transform) != 4:
        raise ValueError(
            "Rigid transform must contain four rows."
        )

    for row in transform:
        if len(row) != 4:
            raise ValueError(
                "Rigid transform must contain four columns."
            )

        if not all(
            isfinite(value)
            for value in row
        ):
            raise ValueError(
                "Rigid transform contains a non-finite value."
            )

    expected_bottom_row = (
        0.0,
        0.0,
        0.0,
        1.0,
    )

    for actual, expected in zip(
        transform[3],
        expected_bottom_row,
    ):
        if abs(actual - expected) > tolerance:
            raise ValueError(
                "Rigid transform has an invalid homogeneous "
                "bottom row."
            )

    rotation_rows = (
        transform[0][:3],
        transform[1][:3],
        transform[2][:3],
    )

    for first_index in range(3):
        for second_index in range(3):
            dot_product = sum(
                rotation_rows[first_index][component]
                * rotation_rows[second_index][component]
                for component in range(3)
            )

            expected = (
                1.0
                if first_index == second_index
                else 0.0
            )

            if abs(dot_product - expected) > tolerance:
                raise ValueError(
                    "Rigid-transform rotation is not "
                    "orthonormal."
                )

    determinant = (
        transform[0][0]
        * (
            transform[1][1] * transform[2][2]
            - transform[1][2] * transform[2][1]
        )
        - transform[0][1]
        * (
            transform[1][0] * transform[2][2]
            - transform[1][2] * transform[2][0]
        )
        + transform[0][2]
        * (
            transform[1][0] * transform[2][1]
            - transform[1][1] * transform[2][0]
        )
    )

    if abs(determinant - 1.0) > tolerance:
        raise ValueError(
            "Rigid-transform rotation determinant is not +1."
        )


def rotation_matrix_from_quaternion_xyzw(
    quaternion_xyzw: QuaternionXYZW,
) -> Matrix4:
    """Create a normalized rotation transform from x,y,z,w."""

    qx, qy, qz, qw = quaternion_xyzw

    norm = sqrt(
        qx * qx
        + qy * qy
        + qz * qz
        + qw * qw
    )

    if (
        not isfinite(norm)
        or norm <= 1.0e-12
    ):
        raise ValueError(
            "Quaternion must be finite and nonzero."
        )

    qx /= norm
    qy /= norm
    qz /= norm
    qw /= norm

    xx = qx * qx
    yy = qy * qy
    zz = qz * qz

    xy = qx * qy
    xz = qx * qz
    yz = qy * qz

    wx = qw * qx
    wy = qw * qy
    wz = qw * qz

    transform: Matrix4 = (
        (
            1.0 - 2.0 * (yy + zz),
            2.0 * (xy - wz),
            2.0 * (xz + wy),
            0.0,
        ),
        (
            2.0 * (xy + wz),
            1.0 - 2.0 * (xx + zz),
            2.0 * (yz - wx),
            0.0,
        ),
        (
            2.0 * (xz - wy),
            2.0 * (yz + wx),
            1.0 - 2.0 * (xx + yy),
            0.0,
        ),
        (0.0, 0.0, 0.0, 1.0),
    )

    validate_rigid_transform(transform)

    return transform


def transform_from_translation_quaternion_xyzw(
    translation_xyz: Vector3,
    quaternion_xyzw: QuaternionXYZW,
) -> Matrix4:
    """Create one rigid transform from translation and quaternion."""

    rotation = rotation_matrix_from_quaternion_xyzw(
        quaternion_xyzw
    )

    transform: Matrix4 = (
        (
            rotation[0][0],
            rotation[0][1],
            rotation[0][2],
            translation_xyz[0],
        ),
        (
            rotation[1][0],
            rotation[1][1],
            rotation[1][2],
            translation_xyz[1],
        ),
        (
            rotation[2][0],
            rotation[2][1],
            rotation[2][2],
            translation_xyz[2],
        ),
        (0.0, 0.0, 0.0, 1.0),
    )

    validate_rigid_transform(transform)

    return transform


def invert_rigid_transform(
    transform: Matrix4,
) -> Matrix4:
    """Invert one rigid transform using R-transpose and -R-transpose*p."""

    validate_rigid_transform(transform)

    r00 = transform[0][0]
    r01 = transform[0][1]
    r02 = transform[0][2]

    r10 = transform[1][0]
    r11 = transform[1][1]
    r12 = transform[1][2]

    r20 = transform[2][0]
    r21 = transform[2][1]
    r22 = transform[2][2]

    px = transform[0][3]
    py = transform[1][3]
    pz = transform[2][3]

    inverse: Matrix4 = (
        (
            r00,
            r10,
            r20,
            -(r00 * px + r10 * py + r20 * pz),
        ),
        (
            r01,
            r11,
            r21,
            -(r01 * px + r11 * py + r21 * pz),
        ),
        (
            r02,
            r12,
            r22,
            -(r02 * px + r12 * py + r22 * pz),
        ),
        (0.0, 0.0, 0.0, 1.0),
    )

    validate_rigid_transform(inverse)

    return inverse


def maximum_matrix4_error(
    first: Matrix4,
    second: Matrix4,
) -> float:
    """Return the largest absolute component difference."""

    return max(
        abs(
            first[row][column]
            - second[row][column]
        )
        for row in range(4)
        for column in range(4)
    )
