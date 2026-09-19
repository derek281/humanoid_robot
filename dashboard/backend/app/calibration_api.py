"""Layer 09-10.30 FastAPI calibration API.

FastAPI never talks directly to motors, ENCOS, or JTC.

Requests are proxied to dashboard_calibration_bridge through a
local Unix-domain socket.
"""

from __future__ import annotations

import json
from pathlib import Path
import socket
from typing import Any, Dict, List

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
)
from pydantic import BaseModel, Field


router = APIRouter(
    prefix="/api/calibration",
    tags=["calibration"],
)


SOCKET_PATH = (
    "/tmp/humanoid_dashboard/"
    "calibration_bridge.sock"
)

SNAPSHOT_ROOT = Path(
    "/tmp/humanoid_dashboard"
)


class StartSessionRequest(BaseModel):
    requested_mode: str = "VIRTUAL"
    requested_joint: str = ""


class EndSessionRequest(BaseModel):
    session_id: str
    save_before_close: bool = False


class ApplyStepRequest(BaseModel):
    session_id: str
    operation: str
    joint_name: str

    bus_name_known: bool = False
    bus_name: str = ""

    motor_id_known: bool = False
    motor_id: int = 0

    ros_reference_deltas: List[float] = Field(
        default_factory=list
    )

    motor_position_deltas: List[float] = Field(
        default_factory=list
    )

    measured_motor_position_known: bool = False
    measured_motor_position_rad: float = 0.0

    desired_ros_reference_known: bool = False
    desired_ros_reference_rad: float = 0.0

    lower_margin_known: bool = False
    lower_margin_rad: float = 0.0

    upper_margin_known: bool = False
    upper_margin_rad: float = 0.0


class SessionRequest(BaseModel):
    session_id: str


class BackupRequest(BaseModel):
    session_id: str
    label: str = ""


class RestoreRequest(BaseModel):
    session_id: str
    backup_path: str
    create_rollback_point: bool = True


class ResetJointRequest(BaseModel):
    session_id: str
    joint_name: str
    confirm_reset: bool = False


def _model_dict(
    model: BaseModel,
) -> Dict[str, Any]:
    if hasattr(
        model,
        "model_dump",
    ):
        return model.model_dump()

    return model.dict()


def _bridge_call(
    action: str,
    payload: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    request = {
        "action": action,
        "payload": payload or {},
    }

    encoded = (
        json.dumps(
            request,
            separators=(",", ":"),
        ).encode(
            "utf-8"
        )
        + b"\n"
    )

    try:
        client = socket.socket(
            socket.AF_UNIX,
            socket.SOCK_STREAM,
        )

        client.settimeout(
            6.5
        )

        client.connect(
            SOCKET_PATH
        )

        with client:
            client.sendall(
                encoded
            )

            buffer = b""

            while (
                b"\n" not in buffer
                and len(buffer)
                < 1024 * 1024
            ):
                chunk = client.recv(
                    65536
                )

                if not chunk:
                    break

                buffer += chunk

    except (
        FileNotFoundError,
        ConnectionRefusedError,
        socket.timeout,
        OSError,
    ) as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "error":
                    "CALIBRATION_ROS_BRIDGE_UNAVAILABLE",
                "detail":
                    str(exc),
            },
        ) from exc

    if not buffer:
        raise HTTPException(
            status_code=502,
            detail={
                "error":
                    "CALIBRATION_ROS_BRIDGE_EMPTY_RESPONSE",
            },
        )

    try:
        response = json.loads(
            buffer.split(
                b"\n",
                1,
            )[0].decode(
                "utf-8"
            )
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={
                "error":
                    "CALIBRATION_ROS_BRIDGE_INVALID_RESPONSE",
                "detail":
                    str(exc),
            },
        ) from exc

    if not response.get(
        "ok",
        False,
    ):
        raise HTTPException(
            status_code=503,
            detail=response,
        )

    return response


def _read_snapshot(
    filename: str,
) -> Dict[str, Any]:
    path = (
        SNAPSHOT_ROOT /
        filename
    )

    if not path.is_file():
        return {
            "available": False,
            "snapshot": filename,
        }

    try:
        data = json.loads(
            path.read_text(
                encoding="utf-8"
            )
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={
                "error":
                    "CALIBRATION_SNAPSHOT_INVALID",
                "snapshot":
                    filename,
                "detail":
                    str(exc),
            },
        ) from exc

    return {
        "available": True,
        "snapshot": filename,
        **data,
    }


@router.get(
    "/bridge/status"
)
def bridge_status():
    return {
        "available":
            Path(
                SOCKET_PATH
            ).exists(),
        "socket_path":
            SOCKET_PATH,
        "transport":
            "unix_domain_socket",
        "ros_service_count":
            10,
        "authorization_policy":
            "JOINT_LIMIT_ONLY",
        "direct_motor_command":
            False,
        "direct_encos_command":
            False,
        "direct_jtc_bypass":
            False,
    }


@router.get(
    "/runtime/status"
)
def get_runtime_status():
    return _bridge_call(
        "get_status"
    )


@router.get(
    "/database"
)
def get_database():
    return _bridge_call(
        "get_database"
    )


@router.get(
    "/joint-record"
)
def get_joint_record(
    joint_name: str = Query(
        default=""
    ),
):
    snapshot = _read_snapshot(
        "calibration_joint_record.json"
    )

    if (
        joint_name
        and snapshot.get(
            "available"
        )
    ):
        data = snapshot.get(
            "data",
            {},
        )

        if (
            data.get(
                "joint_name"
            )
            != joint_name
        ):
            return {
                "available": False,
                "requested_joint":
                    joint_name,
                "message":
                    "latest cached record belongs to another joint",
            }

    return snapshot


@router.get(
    "/event"
)
def get_event():
    return _read_snapshot(
        "calibration_event.json"
    )


@router.get(
    "/supervisor"
)
def get_supervisor():
    return _read_snapshot(
        "calibration_supervisor.json"
    )


@router.get(
    "/diagnostics"
)
def get_diagnostics():
    return _read_snapshot(
        "calibration_diagnostics.json"
    )


@router.post(
    "/session/start"
)
def start_session(
    request: StartSessionRequest,
):
    return _bridge_call(
        "start_session",
        _model_dict(
            request
        ),
    )


@router.post(
    "/session/end"
)
def end_session(
    request: EndSessionRequest,
):
    return _bridge_call(
        "end_session",
        _model_dict(
            request
        ),
    )


@router.post(
    "/apply-step"
)
def apply_step(
    request: ApplyStepRequest,
):
    return _bridge_call(
        "apply_step",
        _model_dict(
            request
        ),
    )


@router.post(
    "/save"
)
def save_database(
    request: SessionRequest,
):
    return _bridge_call(
        "save",
        _model_dict(
            request
        ),
    )


@router.post(
    "/backup"
)
def backup_database(
    request: BackupRequest,
):
    return _bridge_call(
        "backup",
        _model_dict(
            request
        ),
    )


@router.post(
    "/restore"
)
def restore_database(
    request: RestoreRequest,
):
    return _bridge_call(
        "restore",
        _model_dict(
            request
        ),
    )


@router.post(
    "/rollback"
)
def rollback_database(
    request: SessionRequest,
):
    return _bridge_call(
        "rollback",
        _model_dict(
            request
        ),
    )


@router.post(
    "/reset-joint"
)
def reset_joint(
    request: ResetJointRequest,
):
    return _bridge_call(
        "reset_joint",
        _model_dict(
            request
        ),
    )
