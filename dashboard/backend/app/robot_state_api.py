"""Dashboard API for read-only whole-body Robot State."""

from __future__ import annotations

import json
from pathlib import Path
import time

from fastapi import (
    APIRouter,
    HTTPException,
)

from fastapi.responses import (
    JSONResponse,
)


router = APIRouter(
    prefix="/api/robot",
    tags=[
        "robot-state",
    ],
)


SNAPSHOT_PATH = Path(
    "/tmp/humanoid_dashboard/robot_state.json"
)

FRESH_SEC = 1.5


def _read_snapshot() -> dict | None:

    if not SNAPSHOT_PATH.exists():
        return None

    try:

        data = json.loads(
            SNAPSHOT_PATH.read_text(
                encoding="utf-8"
            )
        )

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=(
                "invalid_robot_state_snapshot:"
                +
                type(exc).__name__
            ),
        ) from exc

    if not isinstance(
        data,
        dict,
    ):

        raise HTTPException(
            status_code=500,
            detail="ROBOT_STATE_SNAPSHOT_NOT_OBJECT",
        )

    return data


def _make_payload() -> dict:

    data = _read_snapshot()

    if data is None:

        return {
            "schema_version":
                "humanoid.dashboard.robot-state.v1",

            "timestamp_unix":
                time.time(),

            "age_sec":
                None,

            "online":
                False,

            "reason":
                "ROBOT_STATE_SNAPSHOT_NOT_AVAILABLE",

            "observation_only":
                True,

            "control_authority":
                False,

            "trajectory_gate_authority":
                False,

            "contact":
                None,

            "fall":
                None,

            "floating_base":
                None,

            "state_estimate_valid":
                False,
        }

    if (
        data.get(
            "observation_only"
        )
        is not True
        or
        data.get(
            "control_authority"
        )
        is not False
        or
        data.get(
            "trajectory_gate_authority"
        )
        is not False
    ):

        raise HTTPException(
            status_code=500,
            detail="UNSAFE_ROBOT_STATE_SNAPSHOT_CONTRACT",
        )

    timestamp = float(
        data.get(
            "timestamp_unix",
            0.0,
        )
    )

    age = max(
        0.0,
        time.time()
        -
        timestamp,
    )

    result = dict(
        data
    )

    result[
        "age_sec"
    ] = age

    result[
        "online"
    ] = (
        bool(
            data.get(
                "online",
                False,
            )
        )
        and
        age < FRESH_SEC
    )

    return result


@router.get(
    "/state",
    response_class=JSONResponse,
)
def robot_state():

    payload = _make_payload()

    return JSONResponse(
        status_code=200,
        content=payload,
        headers={
            "Cache-Control":
                "no-store",
        },
    )
