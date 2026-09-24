"""ENCOS raw-state to calibrated ROS-state transform.

Layer 09-10.08 canonical state equations:

    q_calibrated = direction * q_raw + adjust_rad
    v_calibrated = direction * v_raw

where:
    direction in {-1, +1}

The additive position adjustment MUST NOT be applied to velocity.

This module performs pure arithmetic only. It does not load YAML files and it
does not interact with ROS, ros2_control, CAN, or hardware.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Mapping

try:
    from .encos_calibration_table import (
        CalibrationTableEntry,
        EncosCalibrationTable,
    )
except ImportError:
    from app.encos_calibration_table import (
        CalibrationTableEntry,
        EncosCalibrationTable,
    )


class CalibrationTransformError(ValueError):
    """Raised when raw state or transform parameters are invalid."""


@dataclass(frozen=True)
class CalibratedJointState:
    """Calibrated position/velocity result for one command joint."""

    joint_name: str
    raw_position_rad: float
    raw_velocity_rad_s: float
    position_rad: float
    velocity_rad_s: float


def _fail(message: str) -> None:
    raise CalibrationTransformError(message)


def _finite(value: float, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(f"{label} must be numeric")

    result = float(value)

    if not math.isfinite(result):
        _fail(f"{label} must be finite")

    return result


def _validate_entry(entry: CalibrationTableEntry) -> None:
    if entry.direction not in (-1, 1):
        _fail(
            f"{entry.joint_name}: direction must be -1 or +1"
        )

    _finite(
        entry.adjust_rad,
        f"{entry.joint_name}.adjust_rad",
    )


def calibrate_position(
    entry: CalibrationTableEntry,
    raw_position_rad: float,
) -> float:
    """Transform raw ENCOS position into calibrated ROS joint position."""

    _validate_entry(entry)

    raw_position = _finite(
        raw_position_rad,
        f"{entry.joint_name}.raw_position_rad",
    )

    return (
        float(entry.direction) * raw_position
        + float(entry.adjust_rad)
    )


def calibrate_velocity(
    entry: CalibrationTableEntry,
    raw_velocity_rad_s: float,
) -> float:
    """Transform raw ENCOS velocity into calibrated ROS joint velocity.

    adjust_rad is intentionally absent from this equation.
    """

    _validate_entry(entry)

    raw_velocity = _finite(
        raw_velocity_rad_s,
        f"{entry.joint_name}.raw_velocity_rad_s",
    )

    return float(entry.direction) * raw_velocity


def calibrate_joint_state(
    entry: CalibrationTableEntry,
    raw_position_rad: float,
    raw_velocity_rad_s: float,
) -> CalibratedJointState:
    """Transform one joint's raw position and velocity."""

    return CalibratedJointState(
        joint_name=entry.joint_name,
        raw_position_rad=_finite(
            raw_position_rad,
            f"{entry.joint_name}.raw_position_rad",
        ),
        raw_velocity_rad_s=_finite(
            raw_velocity_rad_s,
            f"{entry.joint_name}.raw_velocity_rad_s",
        ),
        position_rad=calibrate_position(
            entry,
            raw_position_rad,
        ),
        velocity_rad_s=calibrate_velocity(
            entry,
            raw_velocity_rad_s,
        ),
    )


def calibrate_state_by_joint(
    table: EncosCalibrationTable,
    raw_state: Mapping[str, tuple[float, float]],
) -> tuple[CalibratedJointState, ...]:
    """Transform a complete 23-joint state mapping in canonical table order.

    raw_state:
        joint_name -> (raw_position_rad, raw_velocity_rad_s)

    The input must contain exactly the same 23 command joints as the table.
    """

    expected = {
        entry.joint_name
        for entry in table.entries
    }
    actual = set(raw_state.keys())

    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        _fail(
            "raw-state joint contract mismatch: "
            f"missing={missing}, extra={extra}"
        )

    result: list[CalibratedJointState] = []

    for entry in table.entries:
        raw_position, raw_velocity = raw_state[entry.joint_name]

        result.append(
            calibrate_joint_state(
                entry,
                raw_position,
                raw_velocity,
            )
        )

    return tuple(result)


def calibrate_state_vectors(
    table: EncosCalibrationTable,
    raw_positions_rad: Iterable[float],
    raw_velocities_rad_s: Iterable[float],
) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Transform complete position/velocity vectors in table order."""

    positions = tuple(raw_positions_rad)
    velocities = tuple(raw_velocities_rad_s)

    expected_count = len(table.entries)

    if len(positions) != expected_count:
        _fail(
            f"raw position vector length={len(positions)}, "
            f"expected={expected_count}"
        )

    if len(velocities) != expected_count:
        _fail(
            f"raw velocity vector length={len(velocities)}, "
            f"expected={expected_count}"
        )

    calibrated_positions: list[float] = []
    calibrated_velocities: list[float] = []

    for index, entry in enumerate(table.entries):
        calibrated_positions.append(
            calibrate_position(
                entry,
                positions[index],
            )
        )

        calibrated_velocities.append(
            calibrate_velocity(
                entry,
                velocities[index],
            )
        )

    return (
        tuple(calibrated_positions),
        tuple(calibrated_velocities),
    )
