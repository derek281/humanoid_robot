#!/usr/bin/env python3
"""Shared contracts and numerical helpers for the Layer 03 repair overlay.

This module deliberately contains no estimator state. It centralizes the exact
25-joint contract, ROS timestamp conversion, quaternion operations, bounded
numeric checks, QoS construction, and compatibility setters used by every node.

The nodes use ``hasattr`` before assigning optional custom-message fields. This
allows the repair overlay to work with the historically documented base
interfaces and with the later additive interface extensions.
"""

from __future__ import annotations

import math
from typing import Any, Iterable, Sequence, Tuple

from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)

NSEC_PER_SEC = 1_000_000_000
GRAVITY_MPS2 = 9.80665

CANONICAL_JOINT_NAMES: tuple[str, ...] = (
    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",
    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",
    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
    "left_wrist_yaw_joint",
    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",
    "right_wrist_yaw_joint",
    "waist_yaw_joint",
    "neck_yaw_joint",
    "neck_pitch_joint",
)

LEFT_LEG_JOINTS = CANONICAL_JOINT_NAMES[0:6]
RIGHT_LEG_JOINTS = CANONICAL_JOINT_NAMES[6:12]


def reliable_qos(depth: int = 10) -> QoSProfile:
    """Return the canonical reliable, volatile, keep-last QoS."""

    return QoSProfile(
        history=HistoryPolicy.KEEP_LAST,
        depth=depth,
        reliability=ReliabilityPolicy.RELIABLE,
        durability=DurabilityPolicy.VOLATILE,
    )


def best_effort_qos(depth: int = 10) -> QoSProfile:
    """Return a sensor-compatible best-effort QoS."""

    return QoSProfile(
        history=HistoryPolicy.KEEP_LAST,
        depth=depth,
        reliability=ReliabilityPolicy.BEST_EFFORT,
        durability=DurabilityPolicy.VOLATILE,
    )


def time_to_ns(stamp: Any) -> int:
    """Convert a ROS builtin_interfaces/Time-like object to nanoseconds."""

    return int(stamp.sec) * NSEC_PER_SEC + int(stamp.nanosec)


def ns_to_time(stamp_ns: int, target: Any) -> None:
    """Assign integer nanoseconds into an existing ROS Time message."""

    target.sec = int(stamp_ns // NSEC_PER_SEC)
    target.nanosec = int(stamp_ns % NSEC_PER_SEC)


def finite(values: Iterable[float]) -> bool:
    """Return true when every numeric value is finite."""

    return all(math.isfinite(float(value)) for value in values)


def clamp(value: float, lower: float, upper: float) -> float:
    """Clamp one scalar into a closed interval."""

    return max(lower, min(upper, value))


def safe_set(message: Any, name: str, value: Any) -> bool:
    """Set a field only when the current custom interface contains it."""

    if not hasattr(message, name):
        return False
    setattr(message, name, value)
    return True


def safe_constant(message_type: Any, name: str, fallback: int) -> int:
    """Read a generated message constant with a deterministic fallback."""

    return int(getattr(message_type, name, fallback))


def quaternion_norm(q: Sequence[float]) -> float:
    """Return the Euclidean norm of an xyzw quaternion."""

    return math.sqrt(sum(float(component) ** 2 for component in q))


def normalize_quaternion(
    q: Sequence[float],
) -> tuple[float, float, float, float]:
    """Normalize an xyzw quaternion and reject a zero/nonfinite input."""

    if len(q) != 4 or not finite(q):
        raise ValueError("quaternion must contain four finite values")

    norm = quaternion_norm(q)

    if norm < 1.0e-9:
        raise ValueError("quaternion norm is zero")

    return tuple(float(component) / norm for component in q)  # type: ignore[return-value]


def quaternion_multiply(
    left: Sequence[float],
    right: Sequence[float],
) -> tuple[float, float, float, float]:
    """Multiply two xyzw quaternions."""

    lx, ly, lz, lw = left
    rx, ry, rz, rw = right

    return (
        lw * rx + lx * rw + ly * rz - lz * ry,
        lw * ry - lx * rz + ly * rw + lz * rx,
        lw * rz + lx * ry - ly * rx + lz * rw,
        lw * rw - lx * rx - ly * ry - lz * rz,
    )


def quaternion_inverse(
    q: Sequence[float],
) -> tuple[float, float, float, float]:
    """Return the inverse of a normalized xyzw quaternion."""

    x, y, z, w = normalize_quaternion(q)
    return (-x, -y, -z, w)


def quaternion_to_rpy(
    q: Sequence[float],
) -> tuple[float, float, float]:
    """Convert an xyzw quaternion into roll, pitch, yaw."""

    x, y, z, w = normalize_quaternion(q)

    sinr_cosp = 2.0 * (w * x + y * z)
    cosr_cosp = 1.0 - 2.0 * (x * x + y * y)
    roll = math.atan2(sinr_cosp, cosr_cosp)

    sinp = 2.0 * (w * y - z * x)
    if abs(sinp) >= 1.0:
        pitch = math.copysign(math.pi / 2.0, sinp)
    else:
        pitch = math.asin(sinp)

    siny_cosp = 2.0 * (w * z + x * y)
    cosy_cosp = 1.0 - 2.0 * (y * y + z * z)
    yaw = math.atan2(siny_cosp, cosy_cosp)

    return roll, pitch, yaw


def yaw_quaternion(yaw: float) -> tuple[float, float, float, float]:
    """Return an xyzw quaternion containing yaw only."""

    half = 0.5 * yaw
    return (0.0, 0.0, math.sin(half), math.cos(half))


def copy_quaternion(target: Any, q: Sequence[float]) -> None:
    """Copy an xyzw tuple into a geometry_msgs/Quaternion-like object."""

    target.x = float(q[0])
    target.y = float(q[1])
    target.z = float(q[2])
    target.w = float(q[3])


def quaternion_from_message(message: Any) -> tuple[float, float, float, float]:
    """Read an xyzw tuple from a Quaternion-like message."""

    return (
        float(message.x),
        float(message.y),
        float(message.z),
        float(message.w),
    )


def diagonal_covariance(
    diagonal: Sequence[float],
) -> list[float]:
    """Create a row-major 6x6 covariance from six diagonal values."""

    if len(diagonal) != 6:
        raise ValueError("six covariance diagonal values are required")

    covariance = [0.0] * 36

    for index, value in enumerate(diagonal):
        covariance[index * 6 + index] = float(value)

    return covariance


def message_joint_map(message: Any) -> dict[str, int]:
    """Validate and index one exact canonical joint-name vector."""

    names = tuple(str(name) for name in message.joint_names)

    if len(names) != len(CANONICAL_JOINT_NAMES):
        raise ValueError(
            f"expected 25 joint names, received {len(names)}"
        )

    if len(set(names)) != len(names):
        raise ValueError("duplicate joint names")

    if set(names) != set(CANONICAL_JOINT_NAMES):
        missing = sorted(set(CANONICAL_JOINT_NAMES) - set(names))
        unexpected = sorted(set(names) - set(CANONICAL_JOINT_NAMES))
        raise ValueError(
            f"joint set mismatch; missing={missing}, unexpected={unexpected}"
        )

    return {name: index for index, name in enumerate(names)}


def diagnostic_array(
    *,
    stamp: Any,
    name: str,
    level: int,
    message: str,
    values: dict[str, Any],
    hardware_id: str = "asimov_v1",
) -> DiagnosticArray:
    """Build one deterministic DiagnosticArray with one status."""

    array = DiagnosticArray()
    array.header.stamp = stamp

    status = DiagnosticStatus()
    status.name = name
    status.hardware_id = hardware_id
    status.level = int(level)
    status.message = str(message)
    status.values = [
        KeyValue(key=str(key), value=str(value))
        for key, value in sorted(values.items())
    ]

    array.status = [status]
    return array


def spin_node(node: Any) -> None:
    """Spin and stop one node without double-shutdown tracebacks."""

    import rclpy
    from rclpy.executors import ExternalShutdownException

    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
