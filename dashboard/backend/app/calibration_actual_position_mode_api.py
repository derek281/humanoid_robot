"""Actual-only position-mode calibration API.

Jogging is RAW-motor-space relative motion, but the command itself reuses the
existing 23-joint JTC POSITION pipeline.  The browser never sends a CAN motor
command directly.

    raw_target = latest_raw + delta_raw

Using the CURRENT persisted transform:
    q_joint_target = direction * raw_target + adjust_rad

All other joints hold latest measured position.
"""

from __future__ import annotations
import time

import asyncio
import json
import math
import os
from pathlib import Path
from typing import Any, Dict
import urllib.error
import urllib.parse
import urllib.request

import yaml

from fastapi import HTTPException
from pydantic import BaseModel

from .calibration_direction_live_api import (
    DirectionUpdateRequest,
    set_calibration_direction,
)
from .encos_decoded_ros_state_observer import encos_decoded_state_observer
from .position_pose_execution_api import (
    POSITION_COMMAND_JOINTS,
    PositionPoseExecuteRequest,
    execute_position_pose,
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]
CALIBRATION_FILE = (
    PROJECT_ROOT / "data" / "calibration" / "encos_calibration.yaml"
)

LOCAL_API_BASE = "http://127.0.0.1:8000"

MIN_JOG_RAD = 0.0001
MAX_JOG_RAD = 0.020
DEFAULT_DURATION_SEC = 0.35



from .encos_raw_calibration_commander import (
    encos_raw_calibration_commander,
)

class PositionJogRequest(BaseModel):
    can_number: int
    motor_id: int
    delta_raw_rad: float
    transition_duration_sec: float = DEFAULT_DURATION_SEC


class SetZeroRequest(BaseModel):
    can_number: int
    motor_id: int
    direction: int


def _validate_address(can_number: int, motor_id: int) -> None:
    if can_number not in (0, 1):
        raise HTTPException(
            status_code=422,
            detail="CAN_NUMBER_MUST_BE_0_OR_1",
        )

    if motor_id <= 0 or motor_id >= 0x7FF:
        raise HTTPException(
            status_code=422,
            detail="MOTOR_ID_MUST_BE_1_TO_2046",
        )


def _database() -> dict:
    try:
        data = yaml.safe_load(
            CALIBRATION_FILE.read_text(encoding="utf-8")
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"CALIBRATION_READ_FAILED: {exc}",
        ) from exc

    if not isinstance(data, dict):
        raise HTTPException(
            status_code=500,
            detail="CALIBRATION_DATABASE_INVALID",
        )

    return data


def _record(joint_name: str) -> dict:
    joints = _database().get("joints")

    if not isinstance(joints, dict):
        raise HTTPException(
            status_code=500,
            detail="CALIBRATION_JOINT_TABLE_MISSING",
        )

    record = joints.get(joint_name)

    if not isinstance(record, dict):
        raise HTTPException(
            status_code=404,
            detail="UNKNOWN_COMMAND_JOINT",
        )

    return record


def _require_mapping(
    joint_name: str,
    can_number: int,
    motor_id: int,
) -> dict:
    record = _record(joint_name)

    if (
        record.get("can_number") is None
        or record.get("motor_id") is None
    ):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "JOINT_MAPPING_NOT_SAVED",
                "message": "Save CAN port + motor ID before jogging.",
            },
        )

    if (
        int(record["can_number"]) != int(can_number)
        or int(record["motor_id"]) != int(motor_id)
    ):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "DRAFT_MAPPING_DIFFERS_FROM_SAVED_MAPPING",
                "saved_can_number": record["can_number"],
                "saved_motor_id": record["motor_id"],
                "requested_can_number": can_number,
                "requested_motor_id": motor_id,
            },
        )

    return record


def _fresh_state(can_number: int, motor_id: int) -> dict:
    state = encos_decoded_state_observer.get(can_number, motor_id)

    if not state.get("available"):
        raise HTTPException(
            status_code=409,
            detail="RAW_ENCOS_STATE_NOT_AVAILABLE",
        )

    if not state.get("fresh"):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "RAW_ENCOS_STATE_STALE",
                "age_sec": state.get("age_sec"),
            },
        )

    value = state.get("raw_position_rad")

    if (
        not isinstance(value, (int, float))
        or not math.isfinite(float(value))
    ):
        raise HTTPException(
            status_code=409,
            detail="RAW_ENCOS_POSITION_INVALID",
        )

    return state


def _http_sync(method: str, path: str, payload: Any = None) -> Any:
    body = None
    headers = {"Accept": "application/json"}

    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    request = urllib.request.Request(
        LOCAL_API_BASE + path,
        data=body,
        headers=headers,
        method=method,
    )

    try:
        with urllib.request.urlopen(request, timeout=3.0) as response:
            raw = response.read()
            return json.loads(raw.decode("utf-8")) if raw else {}

    except urllib.error.HTTPError as exc:
        try:
            detail = json.loads(exc.read().decode("utf-8"))
        except Exception:
            detail = str(exc)

        raise HTTPException(
            status_code=exc.code,
            detail=detail,
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "LOCAL_DASHBOARD_API_UNAVAILABLE",
                "path": path,
                "message": f"{type(exc).__name__}: {exc}",
            },
        ) from exc


async def _http(method: str, path: str, payload: Any = None) -> Any:
    return await asyncio.to_thread(_http_sync, method, path, payload)


def _collect_positions(value: Any, output: Dict[str, float], depth=0) -> None:
    if depth > 8:
        return

    if isinstance(value, list):
        for child in value:
            _collect_positions(child, output, depth + 1)
        return

    if not isinstance(value, dict):
        return

    name = value.get("joint_name") or value.get("name")

    if isinstance(name, str):
        for key in ("q", "position", "position_rad", "measured_position"):
            candidate = value.get(key)

            if (
                isinstance(candidate, (int, float))
                and math.isfinite(float(candidate))
            ):
                output[name] = float(candidate)
                break

    for child in value.values():
        _collect_positions(child, output, depth + 1)


async def _current_positions() -> list[float]:
    telemetry = await _http("GET", "/api/telemetry")
    found: Dict[str, float] = {}
    _collect_positions(telemetry, found)

    result = []
    missing = []

    for canonical in POSITION_COMMAND_JOINTS:
        short = (
            canonical[:-6]
            if canonical.endswith("_joint")
            else canonical
        )

        value = found.get(canonical)
        if value is None:
            value = found.get(short)

        if value is None:
            missing.append(canonical)
        else:
            result.append(float(value))

    if missing:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "CURRENT_23_JOINT_STATE_INCOMPLETE",
                "missing": missing,
            },
        )

    return result


async def get_actual_calibration_mode(
    can_number: int | None = None,
    motor_id: int | None = None,
) -> dict:
    """
    Transport-independent ENCOS calibration readiness.

    WinDevPC does not decide simulation/virtual/physical calibration mode.

    Calibration readiness comes only from decoded ENCOS ROS feedback
    produced by the active NanoPC ENCOS ros2_control backend.
    """
    status = (
        encos_decoded_state_observer.status()
    )

    fresh_count = int(
        status.get(
            "fresh_sample_count",
            0,
        )
        or 0
    )

    selected_motor_fresh = False
    selected_joint = None

    if (
        can_number is not None
        and motor_id is not None
    ):
        try:
            selected = (
                encos_decoded_state_observer.get(
                    int(can_number),
                    int(motor_id),
                )
            )

            selected_motor_fresh = bool(
                selected.get("fresh")
            )

            selected_joint = (
                selected.get("joint_name")
            )

        except Exception:
            selected_motor_fresh = False
            selected_joint = None

    if (
        can_number is not None
        and motor_id is not None
    ):
        encos_ready = selected_motor_fresh
    else:
        encos_ready = fresh_count > 0

    return {
        "ok": True,

        # Compatibility field retained for existing frontend.
        # Here "actual" means a live ENCOS ros2_control calibration
        # runtime is observed; it does NOT mean WinDevPC owns physical
        # output and it does NOT distinguish CAN from VCAN.
        "mode":
            "actual"
            if encos_ready
            else "unavailable",

        "runtime_source":
            "ENCOS_ROS_DECODED_STATE",

        "runtime_connected":
            encos_ready,

        "encos_ready":
            encos_ready,

        "encos_fresh_sample_count":
            fresh_count,

        "selected_motor_fresh":
            selected_motor_fresh,

        "selected_joint":
            selected_joint,

        "calibration_required":
            encos_ready,

        "position_jog_enabled":
            encos_ready,

        "command_mode":
            "POSITION",

        "command_space":
            "RAW_MOTOR",

        "dashboard_socketcan":
            False,

        "runtime_transport_authority":
            "EncosSystemInterface/DriverCore",

        "windevpc_runtime_mode_gate":
            False,

        "health_mode_gate":
            False,

        "simulation_virtual_gate":
            False,
    }

async def get_actual_motor_state(
    can_number: int,
    motor_id: int,
) -> dict:
    _validate_address(can_number, motor_id)
    return encos_decoded_state_observer.get(can_number, motor_id)


async def jog_actual_joint_position(
    joint_name: str,
    request: PositionJogRequest,
) -> dict:
    """Calibration-only RAW MOTOR ENCOS POSITION jog."""

    _validate_address(
        request.can_number,
        request.motor_id,
    )

    delta = float(
        request.delta_raw_rad
    )

    duration = float(
        request.transition_duration_sec
    )

    if (
        not math.isfinite(delta)
        or abs(delta) < MIN_JOG_RAD
        or abs(delta) > MAX_JOG_RAD
    ):
        raise HTTPException(
            status_code=422,
            detail={
                "code":
                    "JOG_STEP_OUT_OF_RANGE",
                "min_abs_rad":
                    MIN_JOG_RAD,
                "max_abs_rad":
                    MAX_JOG_RAD,
            },
        )

    if (
        not math.isfinite(duration)
        or duration < 0.10
        or duration > 2.0
    ):
        raise HTTPException(
            status_code=422,
            detail=
                "JOG_DURATION_OUT_OF_RANGE",
        )

    runtime = (
        await get_actual_calibration_mode(
            request.can_number,
            request.motor_id,
        )
    )

    if not runtime["encos_ready"]:
        raise HTTPException(
            status_code=409,
            detail={
                "code":
                    "ENCOS_CALIBRATION_RUNTIME_UNAVAILABLE",
                "encos_fresh_sample_count":
                    runtime.get(
                        "encos_fresh_sample_count",
                        0,
                    ),
                "selected_motor_fresh":
                    runtime.get(
                        "selected_motor_fresh",
                        False,
                    ),
            },
        )

    _require_mapping(
        joint_name,
        request.can_number,
        request.motor_id,
    )

    state = _fresh_state(
        request.can_number,
        request.motor_id,
    )

    runtime_joint = (
        state.get(
            "joint_name"
        )
    )

    if runtime_joint != joint_name:
        raise HTTPException(
            status_code=409,
            detail={
                "code":
                    "RUNTIME_ADDRESS_JOINT_MISMATCH",
                "selected_joint":
                    joint_name,
                "runtime_joint":
                    runtime_joint,
                "can_number":
                    request.can_number,
                "motor_id":
                    request.motor_id,
            },
        )

    raw_before = float(
        state[
            "raw_position_rad"
        ]
    )

    # Exact raw-motor jog calculation.
    #
    # Increase:
    #   raw_target = raw_before + positive step
    #
    # Decrease:
    #   raw_target = raw_before + negative step
    #
    # NO direction transform.
    # NO adjust/zero transform.
    # NO JTC.
    raw_target = (
        raw_before
        + delta
    )

    if not math.isfinite(
        raw_target
    ):
        raise HTTPException(
            status_code=422,
            detail=
                "RAW_TARGET_NOT_FINITE",
        )

    try:
        command = (
            encos_raw_calibration_commander
            .publish_position(
                can_number=
                    request.can_number,
                motor_id=
                    request.motor_id,
                raw_target_rad=
                    raw_target,
            )
        )

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "code":
                    "RAW_POSITION_COMMAND_PUBLISH_FAILED",
                "message":
                    str(exc),
            },
        ) from exc

    actual = raw_before
    feedback = state

    deadline = (
        time.monotonic()
        + duration
        + 0.75
    )

    tolerance = max(
        0.0005,
        abs(delta) * 0.20,
    )

    while (
        time.monotonic()
        < deadline
    ):
        await asyncio.sleep(
            0.05
        )

        candidate = (
            encos_decoded_state_observer
            .get(
                request.can_number,
                request.motor_id,
            )
        )

        value = candidate.get(
            "raw_position_rad"
        )

        if (
            candidate.get("fresh")
            and
            isinstance(
                value,
                (int, float),
            )
            and
            math.isfinite(
                float(value)
            )
        ):
            feedback = candidate

            actual = float(
                value
            )

            if (
                abs(
                    raw_target
                    - actual
                )
                <= tolerance
            ):
                break

    return {
        "ok":
            True,

        "submitted":
            True,

        "command_mode":
            "POSITION",

        "coordinate_space":
            "RAW_MOTOR",

        "controller":
            "ENCOS_DRIVER_RAW_POSITION",

        "jtc_used":
            False,

        "joint_name":
            joint_name,

        "can_number":
            request.can_number,

        "motor_id":
            request.motor_id,

        "raw_position_before_rad":
            raw_before,

        "delta_raw_rad":
            delta,

        "raw_position_target_rad":
            raw_target,

        "raw_position_actual_rad":
            actual,

        "raw_position_error_rad":
            (
                raw_target
                - actual
            ),

        "direction_applied":
            False,

        "zero_offset_applied":
            False,

        "persisted_direction_used":
            False,

        "persisted_adjust_used":
            False,

        "dashboard_socketcan":
            False,

        "single_can_owner":
            "EncosSystemInterface/DriverCore",

        "raw_calibration_latched_until_restart":
            True,

        "feedback_source":
            feedback.get(
                "source"
            ),

        "feedback_topic":
            feedback.get(
                "source_topic"
            ),

        "execution":
            command,
    }


async def set_actual_joint_zero(
    joint_name: str,
    request: SetZeroRequest,
) -> dict:
    _validate_address(request.can_number, request.motor_id)

    if request.direction not in (-1, 1):
        raise HTTPException(
            status_code=422,
            detail="DIRECTION_MUST_BE_PLUS_OR_MINUS_ONE",
        )

    runtime = await get_actual_calibration_mode(
        request.can_number,
        request.motor_id,
    )

    if not runtime["encos_ready"]:
        raise HTTPException(
            status_code=409,
            detail={
                "code":
                    "ENCOS_CALIBRATION_RUNTIME_UNAVAILABLE",

                "runtime_source":
                    runtime.get("runtime_source"),

                "encos_fresh_sample_count":
                    runtime.get(
                        "encos_fresh_sample_count",
                        0,
                    ),

                "selected_motor_fresh":
                    runtime.get(
                        "selected_motor_fresh",
                        False,
                    ),

                "message":
                    "Fresh decoded ENCOS ROS state is required "
                    "before Set Zero is accepted.",
            },
        )

    _require_mapping(
        joint_name,
        request.can_number,
        request.motor_id,
    )

    state = _fresh_state(
        request.can_number,
        request.motor_id,
    )

    # The decoded runtime address must resolve to the same ROS joint
    # that the operator selected. This prevents a calibration database
    # mapping mismatch from jogging a different physical actuator.
    runtime_joint = state.get(
        "joint_name"
    )

    if runtime_joint != joint_name:
        raise HTTPException(
            status_code=409,
            detail={
                "code":
                    "RUNTIME_ADDRESS_JOINT_MISMATCH",

                "selected_joint":
                    joint_name,

                "runtime_joint":
                    runtime_joint,

                "can_number":
                    request.can_number,

                "motor_id":
                    request.motor_id,

                "message":
                    "Selected logical CAN/ID resolves to a different "
                    "joint in the active ENCOS ros2_control backend.",
            },
        )

    raw_position = float(state["raw_position_rad"])

    # Direction belongs to Calibrator Adjustment and is persisted only when
    # the operator accepts the physical reference point.
    direction_result = set_calibration_direction(
        joint_name,
        DirectionUpdateRequest(direction=int(request.direction)),
    )

    # Reuse the qualified CALIBRATE implementation directly.
    #
    # Do NOT call the local FastAPI server through HTTP here.
    # SET ZERO already executes inside the Dashboard backend process.
    #
    # Qualified equation:
    #   adjust_rad = q_initial - direction * q_raw
    #
    # Direction has just been persisted above, therefore the direct
    # calibrate call reads that authoritative direction from the YAML.
    from .calibration_calibrate_api import (
        CalibrateAdjustmentRequest,
        calibrate_joint_adjustment,
    )

    calibrate_result = calibrate_joint_adjustment(
        joint_name,
        CalibrateAdjustmentRequest(
            raw_position_rad=raw_position,
        ),
    )

    return {
        "ok": True,
        "joint_name": joint_name,
        "can_number": request.can_number,
        "motor_id": request.motor_id,
        "direction": int(request.direction),
        "raw_position_at_zero_rad": raw_position,
        "direction_result": direction_result,
        "calibrate_result": calibrate_result,
        "command_mode": "POSITION",
        "physical_motor_zero_written": False,
        "logical_calibration_zero": True,
        "direct_can_command": False,
    }
