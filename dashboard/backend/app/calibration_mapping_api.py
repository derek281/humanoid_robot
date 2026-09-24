'''Layer 09-10.14 — CAN/ID mapping editing.

This is a field-specific persistence API. It edits only:
    can_number
    motor_id

It does not send CAN frames, alter a motor CAN ID, move a motor,
publish trajectories, switch controllers, or publish joint states.
'''

from __future__ import annotations

import inspect
from pathlib import Path
import threading
from typing import Any, Dict, Optional, Tuple

import yaml
from fastapi import HTTPException
from pydantic import BaseModel

from . import calibration_atomic_writer as _atomic_writer_module
from .calibration_minimal_api import (
    CALIBRATION_FILE,
    COMMAND_JOINTS,
)
from .calibration_yaml_validator import (
    validate_calibration_data,
)


STATE_ONLY_JOINTS = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}


class MappingUpdateRequest(BaseModel):
    can_number: Optional[int] = None
    motor_id: Optional[int] = None


_mapping_write_lock = threading.Lock()


def _read_yaml(path: Path) -> Dict[str, Any]:
    try:
        data = yaml.safe_load(
            path.read_text()
        )
    except Exception as exc:
        raise RuntimeError(
            f"Unable to read calibration YAML {path}: {exc}"
        ) from exc

    if not isinstance(data, dict):
        raise RuntimeError(
            "Calibration YAML root must be a mapping"
        )

    return data


def _writer_candidates() -> Tuple[Any, ...]:
    preferred_names = (
        "atomic_write_calibration_file",
        "atomic_write_calibration",
        "write_calibration_file",
        "write_calibration",
        "save_calibration_file",
        "save_calibration",
        "atomic_save_calibration_file",
        "atomic_save_calibration",
    )

    preferred = []

    for name in preferred_names:
        value = getattr(
            _atomic_writer_module,
            name,
            None,
        )

        if inspect.isfunction(value):
            preferred.append(value)

    fallback = []

    for name, value in vars(
        _atomic_writer_module
    ).items():
        if not inspect.isfunction(value):
            continue

        if getattr(
            value,
            "__module__",
            None,
        ) != _atomic_writer_module.__name__:
            continue

        lowered = name.lower()

        if (
            "write" not in lowered
            and "save" not in lowered
        ):
            continue

        if value in preferred:
            continue

        fallback.append(value)

    return tuple(
        preferred + fallback
    )


def _argument_for_parameter(
    name: str,
    path: Path,
    candidate: Dict[str, Any],
) -> Tuple[bool, Any]:
    lowered = name.lower()

    path_names = {
        "path",
        "file",
        "file_path",
        "filepath",
        "target",
        "target_path",
        "destination",
        "destination_path",
        "calibration_file",
        "calibration_path",
        "output_path",
    }

    data_names = {
        "data",
        "candidate",
        "candidate_data",
        "calibration",
        "calibration_data",
        "document",
        "payload",
        "content",
    }

    if lowered in path_names:
        return True, path

    if lowered in data_names:
        return True, candidate

    if "path" in lowered or "file" in lowered:
        return True, path

    if (
        "data" in lowered
        or "candidate" in lowered
        or "payload" in lowered
    ):
        return True, candidate

    return False, None


def _call_atomic_writer(
    path: Path,
    candidate: Dict[str, Any],
) -> Any:
    '''Invoke the already-qualified Layer 09-10.05 writer.

    The adapter is intentionally limited to top-level writer/save
    functions from calibration_atomic_writer.py. It never implements
    its own replacement/rename persistence path.
    '''

    attempts = []

    for function in _writer_candidates():
        try:
            signature = inspect.signature(
                function
            )
        except Exception as exc:
            attempts.append(
                f"{function.__name__}: signature error {exc}"
            )
            continue

        args = []
        kwargs = {}
        supported = True

        for parameter in signature.parameters.values():
            if parameter.kind in (
                inspect.Parameter.VAR_POSITIONAL,
                inspect.Parameter.VAR_KEYWORD,
            ):
                continue

            known, value = _argument_for_parameter(
                parameter.name,
                path,
                candidate,
            )

            if not known:
                if parameter.default is not inspect._empty:
                    continue

                supported = False
                attempts.append(
                    f"{function.__name__}: unsupported required "
                    f"parameter {parameter.name}"
                )
                break

            if parameter.kind is inspect.Parameter.POSITIONAL_ONLY:
                args.append(value)
            else:
                kwargs[parameter.name] = value

        if not supported:
            continue

        try:
            result = function(
                *args,
                **kwargs,
            )
        except TypeError as exc:
            attempts.append(
                f"{function.__name__}: call TypeError {exc}"
            )
            continue

        if result is False:
            raise RuntimeError(
                f"{function.__name__} returned False"
            )

        return result

    raise RuntimeError(
        "No compatible Layer 09-10.05 atomic writer callable found. "
        "Attempts: "
        + " | ".join(attempts)
    )


def _validate_mapping_pair(
    can_number: Optional[int],
    motor_id: Optional[int],
) -> None:
    if (
        can_number is None
        and motor_id is None
    ):
        return

    if (
        can_number is None
        or motor_id is None
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "CAN_AND_MOTOR_ID_MUST_BE_SET_OR_CLEARED_TOGETHER"
            ),
        )

    if isinstance(can_number, bool) or can_number not in (0, 1):
        raise HTTPException(
            status_code=422,
            detail="CAN_NUMBER_MUST_BE_0_OR_1",
        )

    if (
        isinstance(motor_id, bool)
        or not isinstance(motor_id, int)
        or motor_id < 0
        or motor_id > 65535
    ):
        raise HTTPException(
            status_code=422,
            detail="MOTOR_ID_MUST_BE_0_TO_65535",
        )


def _check_duplicate_mapping(
    data: Dict[str, Any],
    joint_name: str,
    can_number: Optional[int],
    motor_id: Optional[int],
) -> None:
    if (
        can_number is None
        and motor_id is None
    ):
        return

    joints = data.get(
        "joints",
        {},
    )

    for other_name, record in joints.items():
        if other_name == joint_name:
            continue

        if not isinstance(record, dict):
            continue

        if (
            record.get("can_number") == can_number
            and record.get("motor_id") == motor_id
        ):
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "DUPLICATE_CAN_MOTOR_MAPPING",
                    "can_number": can_number,
                    "motor_id": motor_id,
                    "existing_joint": other_name,
                },
            )


def _update_mapping_at_path(
    path: Path,
    joint_name: str,
    can_number: Optional[int],
    motor_id: Optional[int],
) -> Dict[str, Any]:
    if joint_name in STATE_ONLY_JOINTS:
        raise HTTPException(
            status_code=404,
            detail="STATE_ONLY_JOINT_NOT_MAPPABLE",
        )

    if joint_name not in COMMAND_JOINTS:
        raise HTTPException(
            status_code=404,
            detail="UNKNOWN_COMMAND_JOINT",
        )

    _validate_mapping_pair(
        can_number,
        motor_id,
    )

    with _mapping_write_lock:
        data = _read_yaml(path)

        joints = data.get(
            "joints",
        )

        if not isinstance(joints, dict):
            raise HTTPException(
                status_code=500,
                detail="CALIBRATION_JOINT_TABLE_MISSING",
            )

        record = joints.get(
            joint_name,
        )

        if not isinstance(record, dict):
            raise HTTPException(
                status_code=500,
                detail="CALIBRATION_JOINT_RECORD_MISSING",
            )

        _check_duplicate_mapping(
            data,
            joint_name,
            can_number,
            motor_id,
        )

        before = dict(record)

        previous_mapping = (
            record.get("can_number"),
            record.get("motor_id"),
        )

        requested_mapping = (
            can_number,
            motor_id,
        )

        mapping_identity_changed = (
            previous_mapping
            != requested_mapping
        )

        record["can_number"] = can_number
        record["motor_id"] = motor_id

        # Adjustment/calibrated status belongs to the physical motor
        # identity. Never carry an old motor zero across remap/clear.
        #
        # Direction and calibrated joint-space limits are joint/mechanism
        # properties and remain unchanged here.
        if mapping_identity_changed:
            record["adjust_rad"] = 0.0
            record["calibrated"] = False

        try:
            validate_calibration_data(
                data
            )
        except Exception as exc:
            raise HTTPException(
                status_code=422,
                detail=(
                    "CALIBRATION_MAPPING_CANDIDATE_INVALID: "
                    f"{exc}"
                ),
            ) from exc

        changed_fields = {
            key
            for key in record
            if before.get(key) != record.get(key)
        }

        allowed_mapping_change_fields = {
            "can_number",
            "motor_id",
        }

        if mapping_identity_changed:
            allowed_mapping_change_fields.update(
                {
                    "adjust_rad",
                    "calibrated",
                }
            )

            if (
                record.get("adjust_rad") != 0.0
                or record.get("calibrated") is not False
            ):
                raise HTTPException(
                    status_code=500,
                    detail={
                        "code": (
                            "MAPPING_IDENTITY_INVALIDATION_VIOLATION"
                        ),
                        "adjust_rad": record.get("adjust_rad"),
                        "calibrated": record.get("calibrated"),
                    },
                )

        forbidden_changes = (
            changed_fields
            - allowed_mapping_change_fields
        )

        if forbidden_changes:
            raise HTTPException(
                status_code=500,
                detail={
                    "code": "MAPPING_MUTATION_SCOPE_VIOLATION",
                    "fields": sorted(forbidden_changes),
                },
            )

        try:
            _call_atomic_writer(
                path,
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

        persisted = _read_yaml(path)

        persisted_record = persisted[
            "joints"
        ][joint_name]

        if (
            persisted_record.get("can_number")
            != can_number
            or persisted_record.get("motor_id")
            != motor_id
        ):
            raise HTTPException(
                status_code=500,
                detail="PERSISTED_MAPPING_VERIFICATION_FAILED",
            )

        return {
            "updated": bool(
                before.get("can_number") != can_number
                or before.get("motor_id") != motor_id
            ),
            "saved": True,
            "joint_name": joint_name,
            "can_number": can_number,
            "motor_id": motor_id,
            "mapping_state": (
                "UNMAPPED"
                if can_number is None
                else "MAPPED"
            ),
        }


def update_joint_mapping(
    joint_name: str,
    request: MappingUpdateRequest,
) -> Dict[str, Any]:
    return _update_mapping_at_path(
        CALIBRATION_FILE,
        joint_name,
        request.can_number,
        request.motor_id,
    )
