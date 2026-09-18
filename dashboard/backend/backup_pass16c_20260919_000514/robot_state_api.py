"""Read-only dashboard API for whole-body robot state."""

from __future__ import annotations

import json
from pathlib import Path
import time

from fastapi import (
    APIRouter,
    HTTPException,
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


def _read_snapshot():

    if not SNAPSHOT_PATH.exists():
        return None

    try:

        return json.loads(
            SNAPSHOT_PATH.read_text()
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


@router.get(
    "/state"
)
def robot_state():

    data = _read_snapshot()

    if data is None:

        return {
            "schema_version":
                "humanoid.dashboard.robot-state.v1",

            "online":
                False,

            "age_sec":
                None,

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
            detail=(
                "UNSAFE_ROBOT_STATE_SNAPSHOT_CONTRACT"
            ),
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
    ] = bool(
        data.get(
            "online",
            False,
        )
    ) and age < FRESH_SEC

    return result
