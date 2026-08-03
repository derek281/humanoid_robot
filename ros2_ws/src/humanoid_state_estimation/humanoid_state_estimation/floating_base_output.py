"""Pure FloatingBaseState output assembly and frame decomposition."""

from __future__ import annotations

from dataclasses import dataclass
from math import atan2, cos, isfinite, sin, sqrt
from typing import Iterable, Sequence, Tuple

from humanoid_control_msgs.msg import (
    ContactState,
    FloatingBaseState,
)


Vector3 = Tuple[float, float, float]
Quaternion = Tuple[float, float, float, float]


@dataclass(frozen=True)
class OutputCovariancePolicy:
    """Standard deviations used for initial output covariances."""

    pose_position_stddev_m: float
    pose_orientation_stddev_rad: float
    linear_velocity_stddev_mps: float
    angular_velocity_stddev_radps: float


def _require_finite_vector(
    *,
    name: str,
    values: Sequence[float],
    expected_length: int,
) -> Tuple[float, ...]:
    """Validate one fixed-size finite numeric vector."""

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
) -> Quaternion:
    """Normalize one finite XYZW quaternion."""

    x, y, z, w = _require_finite_vector(
        name="quaternion",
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
            "Quaternion norm is too small."
        )

    normalized = (
        x / norm,
        y / norm,
        z / norm,
        w / norm,
    )

    # Use one deterministic hemisphere.
    if normalized[3] < 0.0:
        normalized = tuple(
            -value
            for value in normalized
        )

    return normalized  # type: ignore[return-value]


def quaternion_conjugate_xyzw(
    quaternion: Quaternion,
) -> Quaternion:
    """Return the conjugate of a normalized quaternion."""

    x, y, z, w = quaternion

    return (
        -x,
        -y,
        -z,
        w,
    )


def quaternion_multiply_xyzw(
    first: Quaternion,
    second: Quaternion,
) -> Quaternion:
    """Compose two XYZW quaternions."""

    x1, y1, z1, w1 = first
    x2, y2, z2, w2 = second

    return normalize_quaternion_xyzw(
        (
            w1 * x2
            + x1 * w2
            + y1 * z2
            - z1 * y2,

            w1 * y2
            - x1 * z2
            + y1 * w2
            + z1 * x2,

            w1 * z2
            + x1 * y2
            - y1 * x2
            + z1 * w2,

            w1 * w2
            - x1 * x2
            - y1 * y2
            - z1 * z2,
        )
    )


def rotate_vector_by_quaternion_xyzw(
    quaternion: Quaternion,
    vector: Vector3,
) -> Vector3:
    """Rotate one vector using a normalized XYZW quaternion."""

    q = normalize_quaternion_xyzw(
        quaternion
    )

    vx, vy, vz = _require_finite_vector(
        name="vector",
        values=vector,
        expected_length=3,
    )

    x, y, z, w = q

    # Efficient q * v * q^-1 form.
    tx = 2.0 * (
        y * vz
        - z * vy
    )

    ty = 2.0 * (
        z * vx
        - x * vz
    )

    tz = 2.0 * (
        x * vy
        - y * vx
    )

    return (
        vx + w * tx + y * tz - z * ty,
        vy + w * ty + z * tx - x * tz,
        vz + w * tz + x * ty - y * tx,
    )


def yaw_from_quaternion_xyzw(
    quaternion: Quaternion,
) -> float:
    """Extract yaw from a normalized XYZW quaternion."""

    x, y, z, w = normalize_quaternion_xyzw(
        quaternion
    )

    return atan2(
        2.0 * (
            w * z
            + x * y
        ),
        1.0
        - 2.0 * (
            y * y
            + z * z
        ),
    )


def quaternion_from_yaw_xyzw(
    yaw_rad: float,
) -> Quaternion:
    """Create a yaw-only quaternion."""

    if not isfinite(yaw_rad):
        raise ValueError(
            "Yaw is not finite."
        )

    return (
        0.0,
        0.0,
        sin(0.5 * yaw_rad),
        cos(0.5 * yaw_rad),
    )


def covariance6(
    *,
    translation_stddev: float,
    rotation_stddev: float,
) -> list[float]:
    """Create a six-dimensional diagonal covariance."""

    for name, value in (
        (
            "translation_stddev",
            translation_stddev,
        ),
        (
            "rotation_stddev",
            rotation_stddev,
        ),
    ):
        if (
            not isfinite(value)
            or value <= 0.0
        ):
            raise ValueError(
                f"{name} must be finite and positive."
            )

    result = [0.0] * 36

    translation_variance = (
        translation_stddev
        * translation_stddev
    )

    rotation_variance = (
        rotation_stddev
        * rotation_stddev
    )

    for index in range(3):
        result[index * 6 + index] = (
            translation_variance
        )

    for index in range(3, 6):
        result[index * 6 + index] = (
            rotation_variance
        )

    return result


def map_contact_support_mode(
    contact_support_mode: int,
) -> int:
    """Map ContactState support constants to FloatingBaseState.

    ContactState and FloatingBaseState intentionally use different
    enumerations. In particular, ContactState flight means that no stationary
    support constraint exists, so it maps to FloatingBaseState SUPPORT_NONE.
    """

    mapping = {
        int(ContactState.SUPPORT_UNKNOWN):
            int(FloatingBaseState.SUPPORT_UNKNOWN),

        int(ContactState.SUPPORT_LEFT):
            int(FloatingBaseState.SUPPORT_LEFT),

        int(ContactState.SUPPORT_RIGHT):
            int(FloatingBaseState.SUPPORT_RIGHT),

        int(ContactState.SUPPORT_DOUBLE):
            int(FloatingBaseState.SUPPORT_DOUBLE),
    }

    optional_mapping = (
        (
            "SUPPORT_FLIGHT",
            "SUPPORT_NONE",
        ),
        (
            "SUPPORT_NONE",
            "SUPPORT_NONE",
        ),
        (
            "SUPPORT_TRANSITION",
            "SUPPORT_TRANSITION",
        ),
        (
            "SUPPORT_INCONSISTENT",
            "SUPPORT_INCONSISTENT",
        ),
    )

    for contact_name, output_name in optional_mapping:
        if (
            hasattr(ContactState, contact_name)
            and hasattr(FloatingBaseState, output_name)
        ):
            mapping[
                int(getattr(ContactState, contact_name))
            ] = int(
                getattr(FloatingBaseState, output_name)
            )

    requested_mode = int(
        contact_support_mode
    )

    if requested_mode not in mapping:
        raise ValueError(
            "Unsupported ContactState support mode: "
            f"{requested_mode}."
        )

    return mapping[requested_mode]



def _field_names(
    message: FloatingBaseState,
) -> set[str]:
    """Return generated ROS field names."""

    return set(
        message
        .get_fields_and_field_types()
        .keys()
    )


def _required_alias(
    *,
    message: FloatingBaseState,
    candidates: Iterable[str],
    semantic_name: str,
) -> str:
    """Resolve one required semantic field."""

    fields = _field_names(message)

    for candidate in candidates:
        if candidate in fields:
            return candidate

    raise ValueError(
        f"FloatingBaseState has no field for "
        f"{semantic_name}; candidates="
        f"{tuple(candidates)}."
    )


def _set_required_alias(
    *,
    message: FloatingBaseState,
    candidates: Iterable[str],
    semantic_name: str,
    value,
) -> None:
    """Assign one required aliased field."""

    field_name = _required_alias(
        message=message,
        candidates=candidates,
        semantic_name=semantic_name,
    )

    setattr(
        message,
        field_name,
        value,
    )


def _set_optional_aliases(
    *,
    message: FloatingBaseState,
    candidates: Iterable[str],
    value,
) -> None:
    """Assign every matching optional validity field."""

    fields = _field_names(message)

    for candidate in candidates:
        if candidate in fields:
            setattr(
                message,
                candidate,
                value,
            )


def _assign_stamp(
    *,
    message: FloatingBaseState,
    header_ns: int,
) -> None:
    """Assign one nonnegative ROS timestamp."""

    if header_ns < 0:
        raise ValueError(
            "Header timestamp must be nonnegative."
        )

    message.header.stamp.sec = (
        header_ns
        // 1_000_000_000
    )

    message.header.stamp.nanosec = (
        header_ns
        % 1_000_000_000
    )


def build_floating_base_state(
    *,
    header_ns: int,
    odom_frame_id: str,
    sequence: int,
    epoch: int,
    estimator_mode: int,
    contact_support_mode: int,
    status_code: int,
    status_reason: str,
    pelvis_position_odom_m: Vector3,
    pelvis_orientation_odom_xyzw: Quaternion,
    pelvis_linear_velocity_odom_mps: Vector3,
    pelvis_angular_velocity_pelvis_radps: Vector3,
    covariance_policy: OutputCovariancePolicy,
) -> FloatingBaseState:
    """Assemble one complete frame-correct FloatingBaseState."""

    if not odom_frame_id.strip():
        raise ValueError(
            "odom_frame_id must not be empty."
        )

    if not status_reason.strip():
        raise ValueError(
            "status_reason must not be empty."
        )

    if sequence < 0 or sequence > 0xFFFFFFFFFFFFFFFF:
        raise ValueError(
            "sequence must fit uint64."
        )

    if epoch < 0 or epoch > 0xFFFFFFFF:
        raise ValueError(
            "epoch must fit uint32."
        )

    pelvis_position = _require_finite_vector(
        name="pelvis_position_odom_m",
        values=pelvis_position_odom_m,
        expected_length=3,
    )

    pelvis_orientation = normalize_quaternion_xyzw(
        pelvis_orientation_odom_xyzw
    )

    linear_velocity_odom = _require_finite_vector(
        name="pelvis_linear_velocity_odom_mps",
        values=pelvis_linear_velocity_odom_mps,
        expected_length=3,
    )

    angular_velocity_pelvis = _require_finite_vector(
        name="pelvis_angular_velocity_pelvis_radps",
        values=pelvis_angular_velocity_pelvis_radps,
        expected_length=3,
    )

    yaw_rad = yaw_from_quaternion_xyzw(
        pelvis_orientation
    )

    base_orientation = quaternion_from_yaw_xyzw(
        yaw_rad
    )

    pelvis_orientation_in_base = (
        quaternion_multiply_xyzw(
            quaternion_conjugate_xyzw(
                base_orientation
            ),
            pelvis_orientation,
        )
    )

    linear_velocity_pelvis = (
        rotate_vector_by_quaternion_xyzw(
            quaternion_conjugate_xyzw(
                pelvis_orientation
            ),
            linear_velocity_odom,
        )
    )

    message = FloatingBaseState()

    _assign_stamp(
        message=message,
        header_ns=header_ns,
    )

    message.header.frame_id = odom_frame_id
    message.sequence = int(sequence)

    _set_optional_aliases(
        message=message,
        candidates=(
            "epoch",
            "estimator_epoch",
        ),
        value=int(epoch),
    )

    _set_required_alias(
        message=message,
        candidates=(
            "estimator_mode",
            "mode",
        ),
        semantic_name="estimator mode",
        value=int(estimator_mode),
    )

    _set_required_alias(
        message=message,
        candidates=(
            "support_state",
            "support_mode",
        ),
        semantic_name="support state",
        value=map_contact_support_mode(
            contact_support_mode
        ),
    )

    _set_required_alias(
        message=message,
        candidates=(
            "status_code",
            "status",
        ),
        semantic_name="status code",
        value=int(status_code),
    )

    _set_required_alias(
        message=message,
        candidates=(
            "status_reason",
            "status_message",
        ),
        semantic_name="status reason",
        value=str(status_reason),
    )

    ###########################################################################
    # SUPPORT AND COMPLETE-STATE VALIDITY
    ###########################################################################

    mapped_support_mode = int(
        message.support_mode
    )

    if (
        mapped_support_mode
        == FloatingBaseState.SUPPORT_LEFT
    ):
        message.active_support_anchor = (
            FloatingBaseState.ANCHOR_LEFT
        )

    elif (
        mapped_support_mode
        == FloatingBaseState.SUPPORT_RIGHT
    ):
        message.active_support_anchor = (
            FloatingBaseState.ANCHOR_RIGHT
        )

    elif (
        mapped_support_mode
        == FloatingBaseState.SUPPORT_DOUBLE
    ):
        message.active_support_anchor = (
            FloatingBaseState.ANCHOR_BOTH
        )

    else:
        message.active_support_anchor = (
            FloatingBaseState.ANCHOR_NONE
        )

    message.support_constraint_active = (
        mapped_support_mode
        in (
            FloatingBaseState.SUPPORT_LEFT,
            FloatingBaseState.SUPPORT_RIGHT,
            FloatingBaseState.SUPPORT_DOUBLE,
        )
    )

    message.slip_suspected = False
    message.external_aiding_active = False

    message.orientation_valid = True
    message.heading_valid = True
    message.angular_velocity_valid = True
    message.linear_velocity_valid = True
    message.position_valid = True
    message.height_valid = True

    message.support_valid = (
        message.support_constraint_active
    )

    message.timing_valid = True
    message.complete_state_valid = True

    _set_optional_aliases(
        message=message,
        candidates=(
            "initialized",
        ),
        value=True,
    )

    _set_optional_aliases(
        message=message,
        candidates=(
            "pose_valid",
        ),
        value=True,
    )

    _set_optional_aliases(
        message=message,
        candidates=(
            "twist_valid",
        ),
        value=True,
    )

    _set_optional_aliases(
        message=message,
        candidates=(
            "estimate_valid",
            "valid",
        ),
        value=True,
    )

    base_pose = (
        message
        .base_footprint_pose_in_odom
        .pose
    )

    base_pose.position.x = pelvis_position[0]
    base_pose.position.y = pelvis_position[1]
    base_pose.position.z = 0.0

    (
        base_pose.orientation.x,
        base_pose.orientation.y,
        base_pose.orientation.z,
        base_pose.orientation.w,
    ) = base_orientation

    pelvis_pose = (
        message
        .pelvis_pose_in_base_footprint
        .pose
    )

    pelvis_pose.position.x = 0.0
    pelvis_pose.position.y = 0.0
    pelvis_pose.position.z = pelvis_position[2]

    (
        pelvis_pose.orientation.x,
        pelvis_pose.orientation.y,
        pelvis_pose.orientation.z,
        pelvis_pose.orientation.w,
    ) = pelvis_orientation_in_base

    twist = (
        message
        .pelvis_twist_in_pelvis
        .twist
    )

    (
        twist.linear.x,
        twist.linear.y,
        twist.linear.z,
    ) = linear_velocity_pelvis

    (
        twist.angular.x,
        twist.angular.y,
        twist.angular.z,
    ) = angular_velocity_pelvis

    pose_covariance = covariance6(
        translation_stddev=(
            covariance_policy
            .pose_position_stddev_m
        ),
        rotation_stddev=(
            covariance_policy
            .pose_orientation_stddev_rad
        ),
    )

    twist_covariance = covariance6(
        translation_stddev=(
            covariance_policy
            .linear_velocity_stddev_mps
        ),
        rotation_stddev=(
            covariance_policy
            .angular_velocity_stddev_radps
        ),
    )

    message.base_footprint_pose_in_odom.covariance = (
        list(pose_covariance)
    )

    message.pelvis_pose_in_base_footprint.covariance = (
        list(pose_covariance)
    )

    message.pelvis_twist_in_pelvis.covariance = (
        list(twist_covariance)
    )

    return message
