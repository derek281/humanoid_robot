"""Dashboard 02-65 virtual XVF3800 microphone API."""

from __future__ import annotations

import json
from pathlib import Path
import time

from fastapi import (
    APIRouter,
    HTTPException,
)


router = APIRouter(
    prefix="/api/microphone",
    tags=[
        "microphone",
    ],
)


SNAPSHOT_PATH = Path(
    "/tmp/humanoid_dashboard/microphone_telemetry.json"
)


def _read():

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
                "invalid_microphone_snapshot:"
                +
                type(exc).__name__
            ),
        ) from exc


def _verify(
    data,
):

    if (
        data.get(
            "simulation_only"
        )
        is not True
        or
        data.get(
            "physical_microphone"
        )
        is not False
        or
        data.get(
            "physical_output"
        )
        is not False
        or
        data.get(
            "physical_transport"
        )
        is not False
    ):

        raise HTTPException(
            status_code=500,
            detail="UNSAFE_MICROPHONE_CONTRACT",
        )


@router.get(
    "/status"
)
def microphone_status():

    data = _read()


    if data is None:

        return {
            "ok":
                False,

            "online":
                False,

            "simulation_only":
                True,

            "physical_microphone":
                False,

            "physical_output":
                False,

            "physical_transport":
                False,
        }


    _verify(
        data
    )


    age = max(
        0.0,
        time.time()
        -
        float(
            data.get(
                "timestamp_unix",
                0.0,
            )
        ),
    )


    return {
        "ok":
            True,

        "online":
            age
            <
            1.0,

        "age_sec":
            age,

        "model":
            data.get(
                "model"
            ),

        "channel_count":
            data.get(
                "channel_count"
            ),

        "configured_rate_hz":
            data.get(
                "configured_rate_hz"
            ),

        "vad":
            data.get(
                "vad"
            ),

        "doa_deg":
            data.get(
                "doa_deg"
            ),

        "average_level":
            data.get(
                "average_level"
            ),

        "simulation_only":
            True,

        "virtual_fixture":
            True,

        "physical_microphone":
            False,

        "physical_output":
            False,

        "physical_transport":
            False,
    }


@router.get(
    "/telemetry"
)
def microphone_telemetry():

    data = _read()


    if data is None:

        raise HTTPException(
            status_code=503,
            detail="MICROPHONE_SNAPSHOT_NOT_AVAILABLE",
        )


    _verify(
        data
    )


    return data
