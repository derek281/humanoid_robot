"""
Calibration Dashboard additions.

- Persist direction (+1/-1).
- Read transient raw ENCOS position from a selected CAN number + motor ID.

Changing direction invalidates the old adjust_rad/calibrated result because
direction is part of q_calibrated = direction * q_raw + adjust_rad.

No motor command, CAN transmission, controller switch, JTC action, or
/joint_states publisher is created here.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from fastapi import HTTPException
from pydantic import BaseModel

from .calibration_mapping_api import (
    _mapping_write_lock,
    _read_yaml,
)
from .calibration_atomic_writer import (
    write_calibration_data,
)
from .calibration_yaml_validator import (
    validate_calibration_data,
)
from .encos_decoded_ros_state_observer import (
    encos_decoded_state_observer,
)


PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parents[3]
)

CALIBRATION_FILE = (
    PROJECT_ROOT
    / "data"
    / "calibration"
    / "encos_calibration.yaml"
)

STATE_ONLY_JOINTS = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}


class DirectionUpdateRequest(
    BaseModel
):
    direction: int


def _persist(
    path: Path,
    data: Dict[str, Any],
) -> Any:
    """Persist through the already-qualified Layer 09-10.05 writer."""
    return write_calibration_data(
        path,
        data,
    )


def set_calibration_direction(
    joint_name: str,
    request: DirectionUpdateRequest,
) -> Dict[str, Any]:
    direction = int(
        request.direction
    )

    if direction not in (
        -1,
        1,
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "DIRECTION_MUST_BE_PLUS_OR_MINUS_ONE"
            ),
        )

    if joint_name in STATE_ONLY_JOINTS:
        raise HTTPException(
            status_code=404,
            detail=(
                "STATE_ONLY_JOINT_NOT_CALIBRATABLE"
            ),
        )

    if not CALIBRATION_FILE.is_file():
        raise HTTPException(
            status_code=500,
            detail=(
                "CALIBRATION_FILE_NOT_FOUND"
            ),
        )

    with _mapping_write_lock:
        data = _read_yaml(
            CALIBRATION_FILE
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
                detail=(
                    "CALIBRATION_JOINT_TABLE_MISSING"
                ),
            )

        if joint_name not in joints:
            raise HTTPException(
                status_code=404,
                detail=(
                    "UNKNOWN_COMMAND_JOINT"
                ),
            )

        record = joints[
            joint_name
        ]

        if not isinstance(
            record,
            dict,
        ):
            raise HTTPException(
                status_code=500,
                detail=(
                    "CALIBRATION_JOINT_RECORD_MISSING"
                ),
            )

        previous_direction = int(
            record.get(
                "direction",
                1,
            )
        )

        changed = (
            previous_direction
            != direction
        )

        record[
            "direction"
        ] = direction

        if changed:
            record[
                "adjust_rad"
            ] = 0.0

            record[
                "calibrated"
            ] = False

        try:
            validate_calibration_data(
                data
            )
        except Exception as exc:
            raise HTTPException(
                status_code=422,
                detail=(
                    "CALIBRATION_DIRECTION_CANDIDATE_INVALID: "
                    f"{exc}"
                ),
            ) from exc

        try:
            _persist(
                CALIBRATION_FILE,
                data,
            )
        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail=(
                    "CALIBRATION_DIRECTION_PERSIST_FAILED: "
                    f"{type(exc).__name__}: {exc}"
                ),
            ) from exc

        return {
            "ok": True,
            "joint_name": joint_name,
            "previous_direction": (
                previous_direction
            ),
            "direction": direction,
            "changed": changed,
            "adjust_rad": record.get(
                "adjust_rad"
            ),
            "calibrated": record.get(
                "calibrated"
            ),
            "requires_recalibration": (
                changed
            ),
            "persistent": True,
            "motor_motion": False,
            "direct_can_command": False,
            "jtc_action": False,
            "controller_switch": False,
            "joint_state_publication": False,
        }


def get_live_calibration_motor(
    can_number: int,
    motor_id: int,
) -> Dict[str, Any]:
    if can_number not in (
        0,
        1,
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "CAN_NUMBER_MUST_BE_0_OR_1"
            ),
        )

    if (
        motor_id <= 0
        or motor_id >= 0x7FF
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "MOTOR_ID_MUST_BE_1_TO_2046"
            ),
        )

    return encos_decoded_state_observer.get(
        can_number=can_number,
        motor_id=motor_id,
    )


def get_live_calibration_motor_status() -> Dict[str, Any]:
    return {
        "ok": True,
        **encos_decoded_state_observer.status(),
        "read_only": True,
        "can_transmit": False,
        "encos_query_sent": False,
        "motor_command_sent": False,
    }
