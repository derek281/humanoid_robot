"""Layer 09-10.13 minimal calibration backend API.

This module intentionally exposes only read operations and candidate
validation. It does not move motors, publish trajectories, switch
controllers, write CAN frames, publish joint states, or persist edits.

Persistent field-specific mutations are introduced in later layers.
"""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
import inspect
from pathlib import Path
from typing import Any, Dict, Iterable, List

from fastapi import APIRouter, HTTPException

from .calibration_yaml_validator import (
    load_calibration_file,
    validate_calibration_data,
)
from .encos_calibration_table import load_calibration_table


PROJECT_ROOT = Path(
    "/home/member1/robot_project/humanoid_robot"
)

CALIBRATION_FILE = (
    PROJECT_ROOT
    / "data"
    / "calibration"
    / "encos_calibration.yaml"
)

ASIMOV_SPEC_FILE = (
    PROJECT_ROOT
    / "ros2_ws"
    / "src"
    / "humanoid_hardware"
    / "config"
    / "asimov_v1_joint_map.yaml"
)


COMMAND_JOINTS = (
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


router = APIRouter(
    prefix="/api/calibration",
    tags=["calibration"],
)


def _invoke_table_loader() -> Any:
    """Call the qualified table loader without duplicating its logic."""

    signature = inspect.signature(
        load_calibration_table
    )

    parameters = list(
        signature.parameters.values()
    )

    if not parameters:
        return load_calibration_table()

    args: List[Any] = []
    kwargs: Dict[str, Any] = {}

    for parameter in parameters:
        name = parameter.name.lower()

        if (
            "calibration" in name
            or name in {"cal_file", "cal_path"}
        ):
            value: Any = CALIBRATION_FILE
        elif (
            "engineering" in name
            or "spec" in name
            or "joint_map" in name
            or "limit" in name
        ):
            value = ASIMOV_SPEC_FILE
        elif parameter.default is not inspect._empty:
            continue
        else:
            # Known Layer 09-10.07 contract has two required
            # path-like inputs. If names are unusual, fill
            # required positional parameters in that order.
            value = (
                CALIBRATION_FILE
                if not args and not kwargs
                else ASIMOV_SPEC_FILE
            )

        if parameter.kind in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        ):
            args.append(value)
        elif parameter.kind is inspect.Parameter.KEYWORD_ONLY:
            kwargs[parameter.name] = value
        else:
            raise RuntimeError(
                "Unsupported load_calibration_table signature"
            )

    return load_calibration_table(
        *args,
        **kwargs,
    )


def _table_entries(table: Any) -> Iterable[Any]:
    if isinstance(table, dict):
        return table.values()

    for attribute in (
        "entries",
        "rows",
        "joints",
    ):
        value = getattr(
            table,
            attribute,
            None,
        )

        if value is None:
            continue

        if isinstance(value, dict):
            return value.values()

        return value

    if isinstance(table, (list, tuple)):
        return table

    try:
        return list(table)
    except TypeError as exc:
        raise RuntimeError(
            "Unable to enumerate calibration table entries"
        ) from exc


def _entry_value(
    entry: Any,
    name: str,
) -> Any:
    if isinstance(entry, dict):
        return entry.get(name)

    return getattr(
        entry,
        name,
        None,
    )


def _entry_to_dict(entry: Any) -> Dict[str, Any]:
    if is_dataclass(entry):
        raw = asdict(entry)
    elif isinstance(entry, dict):
        raw = dict(entry)
    else:
        raw = {
            name: getattr(entry, name)
            for name in dir(entry)
            if not name.startswith("_")
            and not callable(
                getattr(entry, name)
            )
        }

    fields = (
        "index",
        "joint_name",
        "can_number",
        "motor_id",
        "direction",
        "adjust_rad",
        "calibrated",
        "original_min_rad",
        "original_max_rad",
        "calibrated_min_rad",
        "calibrated_max_rad",
        "effective_min_rad",
        "effective_max_rad",
    )

    return {
        field: raw.get(field)
        for field in fields
    }


def _load_rows() -> List[Dict[str, Any]]:
    table = _invoke_table_loader()

    by_joint: Dict[str, Dict[str, Any]] = {}

    for entry in _table_entries(table):
        row = _entry_to_dict(entry)
        joint_name = row.get("joint_name")

        if joint_name is None:
            joint_name = _entry_value(
                entry,
                "name",
            )
            row["joint_name"] = joint_name

        if joint_name:
            by_joint[str(joint_name)] = row

    missing = [
        joint
        for joint in COMMAND_JOINTS
        if joint not in by_joint
    ]

    extra = sorted(
        set(by_joint)
        - set(COMMAND_JOINTS)
    )

    if missing or extra:
        raise RuntimeError(
            "Calibration table joint contract mismatch: "
            f"missing={missing}, extra={extra}"
        )

    rows = [
        by_joint[joint]
        for joint in COMMAND_JOINTS
    ]

    if len(rows) != 23:
        raise RuntimeError(
            f"Expected 23 calibration rows, got {len(rows)}"
        )

    return rows


@router.get("/contract")
def calibration_contract() -> Dict[str, Any]:
    """Return the simplified calibration API contract."""

    return {
        "schema_version": 1,
        "architecture": "simplified_encos_calibration",
        "command_joint_count": 23,
        "command_joints": list(COMMAND_JOINTS),
        "state_only_joints": [
            "left_wrist_yaw_joint",
            "right_wrist_yaw_joint",
        ],
        "authoritative_calibration_file": str(
            CALIBRATION_FILE
        ),
        "joint_limit_source": str(
            ASIMOV_SPEC_FILE
        ),
        "mutation_enabled": True,
        "enabled_mutations": [
            "mapping",
            "calibrate_adjustment",
            "calibrated_limits",
        ],
        "mapping_edit_enabled": True,
        "mapping_edit_endpoint": (
            "/api/calibration/joints/{joint_name}/mapping"
        ),
        "calibrate_adjustment_enabled": True,
        "calibrate_adjustment_endpoint": (
            "/api/calibration/joints/{joint_name}/calibrate"
        ),
        "calibrated_limit_edit_enabled": True,
        "calibrated_limit_edit_endpoint": (
            "/api/calibration/joints/{joint_name}/limits"
        ),
        "calibrated_limits_may_expand_specification": False,
        "generic_record_mutation_enabled": False,
        "motor_command_enabled": False,
        "trajectory_command_enabled": False,
        "controller_switch_enabled": False,
        "direct_can_command_enabled": False,
        "joint_state_publication_enabled": False,
        "authorization_policy": "JOINT_LIMIT_ONLY",
    }


@router.get("/table")
def calibration_table() -> Dict[str, Any]:
    """Return the authoritative 23-joint calibration table."""

    try:
        rows = _load_rows()
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"CALIBRATION_TABLE_LOAD_FAILED: {exc}",
        ) from exc

    return {
        "schema_version": 1,
        "joint_count": len(rows),
        "rows": rows,
    }


@router.get("/joints/{joint_name}")
def calibration_joint(
    joint_name: str,
) -> Dict[str, Any]:
    """Return one command-joint calibration row."""

    if joint_name not in COMMAND_JOINTS:
        raise HTTPException(
            status_code=404,
            detail="UNKNOWN_COMMAND_JOINT",
        )

    try:
        rows = _load_rows()
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"CALIBRATION_TABLE_LOAD_FAILED: {exc}",
        ) from exc

    for row in rows:
        if row["joint_name"] == joint_name:
            return row

    raise HTTPException(
        status_code=500,
        detail="CALIBRATION_TABLE_CONTRACT_BROKEN",
    )


@router.post("/validate")
def validate_calibration_candidate(
    candidate: Dict[str, Any],
) -> Dict[str, Any]:
    """Validate a complete candidate without saving it."""

    try:
        result = validate_calibration_data(
            candidate
        )
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail=f"INVALID_CALIBRATION_CANDIDATE: {exc}",
        ) from exc

    return {
        "valid": True,
        "joint_count": 23,
        "validation_result": (
            result
            if isinstance(
                result,
                (dict, list, str, int, float, bool, type(None)),
            )
            else str(result)
        ),
        "saved": False,
    }
