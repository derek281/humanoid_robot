"""Validation for the authoritative ENCOS calibration YAML.

This module is deliberately independent of ROS and FastAPI.

Persistent file:
    data/calibration/encos_calibration.yaml

Layer 09-10 simplified calibration record:
    can_number
    motor_id
    direction
    adjust_rad
    calibrated_limit_min_rad
    calibrated_limit_max_rad
    calibrated

Transient ENCOS telemetry is intentionally forbidden from the persistent
database.

Important semantic distinction:
    calibrated == True means the position adjustment has been accepted.
    It does NOT mean calibrated joint limits have already been configured.

Therefore a calibrated joint may legitimately have:
    calibrated_limit_min_rad: null
    calibrated_limit_max_rad: null

Limit-envelope validation against humanoid_description is added in the
dedicated original-limit integration layer, not here.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

import yaml


SCHEMA_VERSION = 1

COMMAND_JOINTS: tuple[str, ...] = (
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
    "waist_yaw_joint",
    "neck_yaw_joint",
    "neck_pitch_joint",
    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",
    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
)

STATE_ONLY_JOINTS: frozenset[str] = frozenset(
    {
        "left_wrist_yaw_joint",
        "right_wrist_yaw_joint",
    }
)

PERSISTENT_RECORD_FIELDS: frozenset[str] = frozenset(
    {
        "can_number",
        "motor_id",
        "direction",
        "adjust_rad",
        "calibrated_limit_min_rad",
        "calibrated_limit_max_rad",
        "calibrated",
    }
)

FORBIDDEN_TRANSIENT_FIELDS: frozenset[str] = frozenset(
    {
        "raw_position",
        "raw_position_rad",
        "raw_velocity",
        "raw_velocity_rad_s",
        "raw_current",
        "raw_current_a",
        "joint_current",
        "joint_current_a",
        "estimated_torque",
        "estimated_torque_nm",
        "motor_temperature",
        "motor_temperature_c",
        "mos_temperature",
        "mos_temperature_c",
        "temperature",
        "torque",
        "position",
        "velocity",
        "current",
    }
)

ALLOWED_CAN_NUMBERS: frozenset[int] = frozenset({0, 1})
MOTOR_ID_MIN = 0
MOTOR_ID_MAX = 65535


class CalibrationValidationError(ValueError):
    """Raised when the persistent calibration database violates its contract."""


@dataclass(frozen=True)
class JointCalibration:
    """Validated persistent calibration fields for one command joint."""

    can_number: int | None
    motor_id: int | None
    direction: int
    adjust_rad: float
    calibrated_limit_min_rad: float | None
    calibrated_limit_max_rad: float | None
    calibrated: bool

    @property
    def mapped(self) -> bool:
        return self.can_number is not None and self.motor_id is not None

    @property
    def calibrated_limits_configured(self) -> bool:
        return (
            self.calibrated_limit_min_rad is not None
            and self.calibrated_limit_max_rad is not None
        )


@dataclass(frozen=True)
class CalibrationDatabase:
    """Fully validated authoritative calibration database."""

    schema_version: int
    joints: dict[str, JointCalibration]

    def mapped_count(self) -> int:
        return sum(record.mapped for record in self.joints.values())

    def calibrated_count(self) -> int:
        return sum(record.calibrated for record in self.joints.values())

    def calibrated_limit_count(self) -> int:
        return sum(
            record.calibrated_limits_configured
            for record in self.joints.values()
        )


def _fail(message: str) -> None:
    raise CalibrationValidationError(message)


def _is_int_not_bool(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _finite_number(value: Any, path: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(f"{path} must be numeric")

    value_float = float(value)

    if not math.isfinite(value_float):
        _fail(f"{path} must be finite")

    return value_float


def _validate_top_level(data: Any) -> Mapping[str, Any]:
    if not isinstance(data, Mapping):
        _fail("YAML root must be a mapping")

    expected = {"schema_version", "joints"}
    actual = set(data.keys())

    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        _fail(
            "top-level keys mismatch: "
            f"missing={missing}, extra={extra}"
        )

    if data["schema_version"] != SCHEMA_VERSION:
        _fail(
            f"schema_version must equal {SCHEMA_VERSION}; "
            f"got {data['schema_version']!r}"
        )

    joints = data["joints"]

    if not isinstance(joints, Mapping):
        _fail("joints must be a mapping")

    return joints


def _validate_joint_contract(joints: Mapping[str, Any]) -> None:
    actual_names = list(joints.keys())

    missing = [name for name in COMMAND_JOINTS if name not in joints]
    extra = [name for name in actual_names if name not in COMMAND_JOINTS]

    if missing or extra:
        _fail(
            "command-joint contract mismatch: "
            f"missing={missing}, extra={extra}"
        )

    if len(joints) != len(COMMAND_JOINTS):
        _fail(
            f"expected {len(COMMAND_JOINTS)} command joints; "
            f"got {len(joints)}"
        )

    state_only_present = sorted(STATE_ONLY_JOINTS.intersection(joints))
    if state_only_present:
        _fail(
            "state-only wrist joints are forbidden: "
            f"{state_only_present}"
        )

    # Canonical ordering is intentional. It keeps diffs, UI tables and
    # generated runtime tables deterministic.
    if tuple(actual_names) != COMMAND_JOINTS:
        _fail(
            "joint order is not canonical; expected "
            + ", ".join(COMMAND_JOINTS)
        )


def _validate_record_fields(
    joint_name: str,
    record: Any,
) -> Mapping[str, Any]:
    if not isinstance(record, Mapping):
        _fail(f"{joint_name} record must be a mapping")

    fields = set(record.keys())

    forbidden = sorted(fields & FORBIDDEN_TRANSIENT_FIELDS)
    if forbidden:
        _fail(
            f"{joint_name} persists transient field(s): {forbidden}"
        )

    if fields != PERSISTENT_RECORD_FIELDS:
        missing = sorted(PERSISTENT_RECORD_FIELDS - fields)
        extra = sorted(fields - PERSISTENT_RECORD_FIELDS)
        _fail(
            f"{joint_name} field contract mismatch: "
            f"missing={missing}, extra={extra}"
        )

    return record


def _validate_record(
    joint_name: str,
    record: Mapping[str, Any],
) -> JointCalibration:
    prefix = f"joints.{joint_name}"

    can_number = record["can_number"]
    motor_id = record["motor_id"]
    direction = record["direction"]
    adjust_rad = record["adjust_rad"]
    limit_min = record["calibrated_limit_min_rad"]
    limit_max = record["calibrated_limit_max_rad"]
    calibrated = record["calibrated"]

    if can_number is not None:
        if not _is_int_not_bool(can_number):
            _fail(f"{prefix}.can_number must be int or null")

        if can_number not in ALLOWED_CAN_NUMBERS:
            _fail(
                f"{prefix}.can_number must be one of "
                f"{sorted(ALLOWED_CAN_NUMBERS)} or null"
            )

    if motor_id is not None:
        if not _is_int_not_bool(motor_id):
            _fail(f"{prefix}.motor_id must be int or null")

        if not MOTOR_ID_MIN <= motor_id <= MOTOR_ID_MAX:
            _fail(
                f"{prefix}.motor_id must be in "
                f"[{MOTOR_ID_MIN}, {MOTOR_ID_MAX}]"
            )

    if (can_number is None) != (motor_id is None):
        _fail(
            f"{prefix} mapping must provide both can_number and motor_id "
            "or leave both null"
        )

    if not _is_int_not_bool(direction) or direction not in (-1, 1):
        _fail(f"{prefix}.direction must be exactly +1 or -1")

    adjust_value = _finite_number(
        adjust_rad,
        f"{prefix}.adjust_rad",
    )

    if (limit_min is None) != (limit_max is None):
        _fail(
            f"{prefix} calibrated limits must both be null "
            "or both be numeric"
        )

    min_value: float | None = None
    max_value: float | None = None

    if limit_min is not None:
        min_value = _finite_number(
            limit_min,
            f"{prefix}.calibrated_limit_min_rad",
        )
        max_value = _finite_number(
            limit_max,
            f"{prefix}.calibrated_limit_max_rad",
        )

        assert max_value is not None

        if min_value >= max_value:
            _fail(
                f"{prefix} calibrated limit min must be < max"
            )

    if not isinstance(calibrated, bool):
        _fail(f"{prefix}.calibrated must be boolean")

    # CALIBRATE operates on a selected mapped physical address.
    # It does not require calibrated limits to have been configured.
    if calibrated and (can_number is None or motor_id is None):
        _fail(
            f"{prefix}.calibrated cannot be true while CAN/ID is unmapped"
        )

    return JointCalibration(
        can_number=can_number,
        motor_id=motor_id,
        direction=direction,
        adjust_rad=adjust_value,
        calibrated_limit_min_rad=min_value,
        calibrated_limit_max_rad=max_value,
        calibrated=calibrated,
    )


def validate_calibration_data(data: Any) -> CalibrationDatabase:
    """Validate already-parsed calibration data.

    Raises:
        CalibrationValidationError: if the contract is violated.
    """

    joints = _validate_top_level(data)
    _validate_joint_contract(joints)

    validated: dict[str, JointCalibration] = {}
    address_owner: dict[tuple[int, int], str] = {}

    for joint_name in COMMAND_JOINTS:
        raw_record = _validate_record_fields(
            joint_name,
            joints[joint_name],
        )
        record = _validate_record(
            joint_name,
            raw_record,
        )

        if record.mapped:
            assert record.can_number is not None
            assert record.motor_id is not None

            address = (record.can_number, record.motor_id)
            previous = address_owner.get(address)

            if previous is not None:
                _fail(
                    "duplicate physical address "
                    f"CAN={address[0]}, ID={address[1]} "
                    f"used by {previous} and {joint_name}"
                )

            address_owner[address] = joint_name

        validated[joint_name] = record

    return CalibrationDatabase(
        schema_version=SCHEMA_VERSION,
        joints=validated,
    )


def load_calibration_file(path: str | Path) -> CalibrationDatabase:
    """Load and validate a calibration YAML file."""

    path_obj = Path(path)

    if not path_obj.is_file():
        _fail(f"calibration file not found: {path_obj}")

    try:
        raw = yaml.safe_load(path_obj.read_text())
    except yaml.YAMLError as exc:
        _fail(f"invalid YAML syntax in {path_obj}: {exc}")

    return validate_calibration_data(raw)


def validation_summary(
    database: CalibrationDatabase,
    path: str | Path | None = None,
) -> dict[str, Any]:
    """Return JSON-friendly validation metadata."""

    return {
        "valid": True,
        "schema_version": database.schema_version,
        "command_joint_count": len(database.joints),
        "mapped_count": database.mapped_count(),
        "calibrated_count": database.calibrated_count(),
        "calibrated_limit_count": database.calibrated_limit_count(),
        "path": str(path) if path is not None else None,
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate the Humanoid Robot authoritative ENCOS "
            "calibration YAML."
        )
    )
    parser.add_argument(
        "path",
        type=Path,
        help="Path to encos_calibration.yaml",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print JSON validation summary.",
    )
    return parser


def main() -> int:
    args = _build_parser().parse_args()

    try:
        database = load_calibration_file(args.path)
    except CalibrationValidationError as exc:
        if args.json:
            print(
                json.dumps(
                    {
                        "valid": False,
                        "error": str(exc),
                        "path": str(args.path),
                    },
                    sort_keys=True,
                )
            )
        else:
            print(f"[FAIL] {exc}")
        return 2

    summary = validation_summary(database, args.path)

    if args.json:
        print(json.dumps(summary, sort_keys=True))
    else:
        print("[PASS] calibration YAML valid")
        print(f"[PASS] schema_version={summary['schema_version']}")
        print(
            "[PASS] command_joint_count="
            f"{summary['command_joint_count']}"
        )
        print(f"[INFO] mapped_count={summary['mapped_count']}")
        print(
            "[INFO] calibrated_count="
            f"{summary['calibrated_count']}"
        )
        print(
            "[INFO] calibrated_limit_count="
            f"{summary['calibrated_limit_count']}"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
