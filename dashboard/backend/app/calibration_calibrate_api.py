'''Layer 09-10.15 — CALIBRATE adjustment calculation.

The CALIBRATE operation is a reference-frame calculation only.

    adjust_rad = q_initial - direction * q_raw

It does not command or move the motor and it does not send an ENCOS
set-zero command. q_initial comes from the one authoritative initial
pose in motion_library.db. direction comes from encos_calibration.yaml.
The request supplies only the raw decoded ENCOS position sample.
'''

from __future__ import annotations

import json
import math
from pathlib import Path
import sys
import threading
from typing import Any, Dict

import yaml
from fastapi import HTTPException
from pydantic import BaseModel

from .calibration_atomic_writer import (
    write_calibration_data,
)
from .calibration_minimal_api import (
    CALIBRATION_FILE,
    COMMAND_JOINTS,
    PROJECT_ROOT,
)
from .calibration_yaml_validator import (
    validate_calibration_data,
)


MOTION_LIBRARY_DB = (
    PROJECT_ROOT
    / "data"
    / "motion_library.db"
)

MOTION_LIBRARY_SOURCE_ROOT = (
    PROJECT_ROOT
    / "ros2_ws"
    / "src"
    / "humanoid_motion_library"
)

STATE_ONLY_JOINTS = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}


class CalibrateAdjustmentRequest(BaseModel):
    raw_position_rad: float


_calibration_write_lock = threading.Lock()


def calculate_adjustment(
    q_initial: float,
    direction: int,
    q_raw: float,
) -> float:
    '''Return q_initial - direction*q_raw with strict finite checks.'''

    if direction not in (-1, 1):
        raise ValueError(
            "direction must be -1 or +1"
        )

    q_initial = float(q_initial)
    q_raw = float(q_raw)

    if not math.isfinite(q_initial):
        raise ValueError(
            "q_initial must be finite"
        )

    if not math.isfinite(q_raw):
        raise ValueError(
            "q_raw must be finite"
        )

    adjust = (
        q_initial
        - float(direction) * q_raw
    )

    if not math.isfinite(adjust):
        raise ValueError(
            "calculated adjust_rad is not finite"
        )

    return adjust


def _read_yaml(
    path: Path,
) -> Dict[str, Any]:
    data = yaml.safe_load(
        path.read_text()
    )

    if not isinstance(data, dict):
        raise RuntimeError(
            "Calibration YAML root must be a mapping"
        )

    return data


def _load_motion_library_class():
    root = str(
        MOTION_LIBRARY_SOURCE_ROOT
    )

    if root not in sys.path:
        sys.path.insert(
            0,
            root,
        )

    from humanoid_motion_library.motion_library_db import (
        MotionLibraryDB,
    )

    return MotionLibraryDB


def _initial_pose_joint_position(
    joint_name: str,
    *,
    database_path: Path | None = None,
) -> tuple[float, str]:
    MotionLibraryDB = (
        _load_motion_library_class()
    )

    path = (
        MOTION_LIBRARY_DB
        if database_path is None
        else Path(database_path)
    )

    library = MotionLibraryDB(
        str(path)
    )

    pose = library.get_initial_pose()

    joint_names = pose.get(
        "joint_names"
    )

    positions = pose.get(
        "positions"
    )

    # Compatibility fallback for raw row-like representations.
    if joint_names is None:
        raw = pose.get(
            "joint_names_json"
        )

        if isinstance(raw, str):
            joint_names = json.loads(
                raw
            )

    if positions is None:
        raw = pose.get(
            "positions_json"
        )

        if isinstance(raw, str):
            positions = json.loads(
                raw
            )

    if not isinstance(
        joint_names,
        list,
    ):
        raise RuntimeError(
            "Initial pose joint_names must be a list"
        )

    if not isinstance(
        positions,
        list,
    ):
        raise RuntimeError(
            "Initial pose positions must be a list"
        )

    if len(joint_names) != 23:
        raise RuntimeError(
            f"Initial pose joint count={len(joint_names)}, expected=23"
        )

    if len(positions) != 23:
        raise RuntimeError(
            f"Initial pose position count={len(positions)}, expected=23"
        )

    if joint_names != list(
        COMMAND_JOINTS
    ):
        raise RuntimeError(
            "Initial pose joint order does not match "
            "the canonical 23 command joints"
        )

    try:
        index = joint_names.index(
            joint_name
        )
    except ValueError as exc:
        raise RuntimeError(
            f"Joint {joint_name!r} absent from initial pose"
        ) from exc

    q_initial = float(
        positions[index]
    )

    if not math.isfinite(
        q_initial
    ):
        raise RuntimeError(
            f"Initial pose value for {joint_name} is not finite"
        )

    pose_name = str(
        pose.get(
            "name",
            "",
        )
    )

    return (
        q_initial,
        pose_name,
    )


def _calibrate_adjustment_at_path(
    path: Path,
    joint_name: str,
    raw_position_rad: float,
    *,
    motion_database_path: Path | None = None,
) -> Dict[str, Any]:
    if joint_name in STATE_ONLY_JOINTS:
        raise HTTPException(
            status_code=404,
            detail="STATE_ONLY_JOINT_NOT_CALIBRATABLE",
        )

    if joint_name not in COMMAND_JOINTS:
        raise HTTPException(
            status_code=404,
            detail="UNKNOWN_COMMAND_JOINT",
        )

    try:
        q_raw = float(
            raw_position_rad
        )
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail="RAW_POSITION_MUST_BE_FINITE",
        ) from exc

    if not math.isfinite(
        q_raw
    ):
        raise HTTPException(
            status_code=422,
            detail="RAW_POSITION_MUST_BE_FINITE",
        )

    with _calibration_write_lock:
        data = _read_yaml(
            Path(path)
        )

        joints = data.get(
            "joints"
        )

        if not isinstance(
            joints,
            dict,
        ):
            raise HTTPException(
                status_code=500,
                detail="CALIBRATION_JOINT_TABLE_MISSING",
            )

        record = joints.get(
            joint_name
        )

        if not isinstance(
            record,
            dict,
        ):
            raise HTTPException(
                status_code=500,
                detail="CALIBRATION_JOINT_RECORD_MISSING",
            )

        can_number = record.get(
            "can_number"
        )

        motor_id = record.get(
            "motor_id"
        )

        if (
            can_number is None
            or motor_id is None
        ):
            raise HTTPException(
                status_code=409,
                detail="JOINT_MUST_BE_MAPPED_BEFORE_CALIBRATE",
            )

        direction = record.get(
            "direction"
        )

        if direction not in (
            -1,
            1,
        ):
            raise HTTPException(
                status_code=422,
                detail="CALIBRATION_DIRECTION_INVALID",
            )

        try:
            (
                q_initial,
                initial_pose_name,
            ) = _initial_pose_joint_position(
                joint_name,
                database_path=motion_database_path,
            )
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail=(
                    "INITIAL_POSE_LOOKUP_FAILED: "
                    f"{exc}"
                ),
            ) from exc

        try:
            adjust_rad = (
                calculate_adjustment(
                    q_initial,
                    direction,
                    q_raw,
                )
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=str(exc),
            ) from exc

        before = dict(
            record
        )

        record[
            "adjust_rad"
        ] = adjust_rad

        record[
            "calibrated"
        ] = True

        try:
            validate_calibration_data(
                data
            )
        except Exception as exc:
            raise HTTPException(
                status_code=422,
                detail=(
                    "CALIBRATION_ADJUSTMENT_CANDIDATE_INVALID: "
                    f"{exc}"
                ),
            ) from exc

        changed_fields = {
            key
            for key in record
            if before.get(
                key
            ) != record.get(
                key
            )
        }

        forbidden = (
            changed_fields
            - {
                "adjust_rad",
                "calibrated",
            }
        )

        if forbidden:
            raise HTTPException(
                status_code=500,
                detail={
                    "code": (
                        "CALIBRATE_MUTATION_SCOPE_VIOLATION"
                    ),
                    "fields": sorted(
                        forbidden
                    ),
                },
            )

        try:
            result = (
                write_calibration_data(
                    Path(path),
                    data,
                )
            )
        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail=(
                    "ATOMIC_CALIBRATION_WRITE_FAILED: "
                    f"{exc}"
                ),
            ) from exc

        if result is False:
            raise HTTPException(
                status_code=500,
                detail="ATOMIC_CALIBRATION_WRITE_RETURNED_FALSE",
            )

        persisted = _read_yaml(
            Path(path)
        )

        persisted_record = (
            persisted[
                "joints"
            ][
                joint_name
            ]
        )

        if not math.isclose(
            float(
                persisted_record[
                    "adjust_rad"
                ]
            ),
            adjust_rad,
            rel_tol=0.0,
            abs_tol=1e-12,
        ):
            raise HTTPException(
                status_code=500,
                detail="PERSISTED_ADJUSTMENT_VERIFICATION_FAILED",
            )

        if (
            persisted_record.get(
                "calibrated"
            )
            is not True
        ):
            raise HTTPException(
                status_code=500,
                detail="PERSISTED_CALIBRATED_FLAG_VERIFICATION_FAILED",
            )

        return {
            "saved": True,
            "calibrated": True,
            "joint_name": joint_name,
            "can_number": can_number,
            "motor_id": motor_id,
            "direction": direction,
            "raw_position_rad": q_raw,
            "initial_position_rad": q_initial,
            "initial_pose_name": initial_pose_name,
            "adjust_rad": adjust_rad,
            "formula": (
                "adjust_rad = "
                "q_initial - direction * q_raw"
            ),
            "motor_motion_requested": False,
            "can_set_zero_requested": False,
            "trajectory_requested": False,
        }


def calibrate_joint_adjustment(
    joint_name: str,
    request: CalibrateAdjustmentRequest,
) -> Dict[str, Any]:
    return _calibrate_adjustment_at_path(
        CALIBRATION_FILE,
        joint_name,
        request.raw_position_rad,
    )
