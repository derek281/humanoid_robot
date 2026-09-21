'''Layer 09-10.16 — calibrated-limit management.

Persistent fields:
    calibrated_limit_min_rad
    calibrated_limit_max_rad

Original limits are always loaded from the saved Asimov specification
joint-map source through the already-qualified engineering_joint_limits
module.

A calibrated pair may narrow the specification envelope. It may never
expand beyond that envelope. null/null clears the calibrated pair and
therefore restores the original specification as the effective limit.
'''

from __future__ import annotations

import math
from pathlib import Path
import threading
from typing import Any, Dict, Optional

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
from .engineering_joint_limits import (
    compute_effective_limit,
    load_engineering_joint_limits,
)


ASIMOV_SPEC_FILE = (
    PROJECT_ROOT
    / "ros2_ws"
    / "src"
    / "humanoid_hardware"
    / "config"
    / "asimov_v1_joint_map.yaml"
)

STATE_ONLY_JOINTS = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}


class CalibratedLimitUpdateRequest(BaseModel):
    calibrated_limit_min_rad: Optional[float] = None
    calibrated_limit_max_rad: Optional[float] = None


_limit_write_lock = threading.Lock()


def _read_yaml(
    path: Path,
) -> Dict[str, Any]:
    data = yaml.safe_load(
        path.read_text()
    )

    if not isinstance(
        data,
        dict,
    ):
        raise RuntimeError(
            "Calibration YAML root must be a mapping"
        )

    return data


def _validate_request_pair(
    minimum: Optional[float],
    maximum: Optional[float],
) -> tuple[Optional[float], Optional[float]]:
    if (
        minimum is None
        and maximum is None
    ):
        return (
            None,
            None,
        )

    if (
        minimum is None
        or maximum is None
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "CALIBRATED_MIN_MAX_MUST_BE_SET_OR_CLEARED_TOGETHER"
            ),
        )

    try:
        minimum_value = float(
            minimum
        )
        maximum_value = float(
            maximum
        )
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail="CALIBRATED_LIMITS_MUST_BE_FINITE",
        ) from exc

    if (
        not math.isfinite(
            minimum_value
        )
        or not math.isfinite(
            maximum_value
        )
    ):
        raise HTTPException(
            status_code=422,
            detail="CALIBRATED_LIMITS_MUST_BE_FINITE",
        )

    if (
        minimum_value
        >= maximum_value
    ):
        raise HTTPException(
            status_code=422,
            detail="CALIBRATED_MIN_MUST_BE_LESS_THAN_MAX",
        )

    return (
        minimum_value,
        maximum_value,
    )


def _update_limits_at_path(
    path: Path,
    joint_name: str,
    calibrated_limit_min_rad: Optional[float],
    calibrated_limit_max_rad: Optional[float],
    *,
    specification_path: Path | None = None,
) -> Dict[str, Any]:
    if joint_name in STATE_ONLY_JOINTS:
        raise HTTPException(
            status_code=404,
            detail="STATE_ONLY_JOINT_NOT_LIMIT_EDITABLE",
        )

    if joint_name not in COMMAND_JOINTS:
        raise HTTPException(
            status_code=404,
            detail="UNKNOWN_COMMAND_JOINT",
        )

    (
        requested_min,
        requested_max,
    ) = _validate_request_pair(
        calibrated_limit_min_rad,
        calibrated_limit_max_rad,
    )

    spec_path = (
        ASIMOV_SPEC_FILE
        if specification_path is None
        else Path(
            specification_path
        )
    )

    try:
        engineering_limits = (
            load_engineering_joint_limits(
                spec_path
            )
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "ENGINEERING_LIMIT_SOURCE_FAILED: "
                f"{exc}"
            ),
        ) from exc

    engineering = engineering_limits[
        joint_name
    ]

    if requested_min is not None:
        if (
            requested_min
            < engineering.lower_rad
        ):
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "CALIBRATED_MIN_BELOW_ORIGINAL_MIN",
                    "original_min_rad": engineering.lower_rad,
                    "requested_min_rad": requested_min,
                },
            )

        if (
            requested_max
            > engineering.upper_rad
        ):
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "CALIBRATED_MAX_ABOVE_ORIGINAL_MAX",
                    "original_max_rad": engineering.upper_rad,
                    "requested_max_rad": requested_max,
                },
            )

    try:
        effective = compute_effective_limit(
            engineering,
            requested_min,
            requested_max,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=422,
            detail=(
                "CALIBRATED_LIMIT_PAIR_INVALID: "
                f"{exc}"
            ),
        ) from exc

    with _limit_write_lock:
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

        before = dict(
            record
        )

        record[
            "calibrated_limit_min_rad"
        ] = requested_min

        record[
            "calibrated_limit_max_rad"
        ] = requested_max

        try:
            validate_calibration_data(
                data
            )
        except Exception as exc:
            raise HTTPException(
                status_code=422,
                detail=(
                    "CALIBRATED_LIMIT_CANDIDATE_INVALID: "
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

        forbidden_changes = (
            changed_fields
            - {
                "calibrated_limit_min_rad",
                "calibrated_limit_max_rad",
            }
        )

        if forbidden_changes:
            raise HTTPException(
                status_code=500,
                detail={
                    "code": "LIMIT_MUTATION_SCOPE_VIOLATION",
                    "fields": sorted(
                        forbidden_changes
                    ),
                },
            )

        try:
            result = write_calibration_data(
                Path(path),
                data,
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

        persisted_record = persisted[
            "joints"
        ][
            joint_name
        ]

        if (
            persisted_record.get(
                "calibrated_limit_min_rad"
            )
            != requested_min
        ):
            raise HTTPException(
                status_code=500,
                detail="PERSISTED_CALIBRATED_MIN_VERIFICATION_FAILED",
            )

        if (
            persisted_record.get(
                "calibrated_limit_max_rad"
            )
            != requested_max
        ):
            raise HTTPException(
                status_code=500,
                detail="PERSISTED_CALIBRATED_MAX_VERIFICATION_FAILED",
            )

        configured = (
            requested_min is not None
            and requested_max is not None
        )

        return {
            "saved": True,
            "joint_name": joint_name,
            "calibrated_limits_configured": configured,
            "original_min_rad": engineering.lower_rad,
            "original_max_rad": engineering.upper_rad,
            "calibrated_limit_min_rad": requested_min,
            "calibrated_limit_max_rad": requested_max,
            "effective_min_rad": effective.lower_rad,
            "effective_max_rad": effective.upper_rad,
            "specification_expansion_allowed": False,
        }


def update_joint_calibrated_limits(
    joint_name: str,
    request: CalibratedLimitUpdateRequest,
) -> Dict[str, Any]:
    return _update_limits_at_path(
        CALIBRATION_FILE,
        joint_name,
        request.calibrated_limit_min_rad,
        request.calibrated_limit_max_rad,
    )
