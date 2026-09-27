"""Dashboard ReSpeaker XVF3800 microphone telemetry API."""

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

    required_boolean_fields = (
        "simulation_only",
        "virtual_fixture",
        "physical_microphone",
        "physical_output",
        "physical_transport",
    )

    for field in required_boolean_fields:

        if not isinstance(
            data.get(field),
            bool,
        ):

            raise HTTPException(
                status_code=500,
                detail=(
                    "INVALID_MICROPHONE_CONTRACT:"
                    + field
                ),
            )


    virtual_fixture = data.get(
        "virtual_fixture"
    )

    physical_microphone = data.get(
        "physical_microphone"
    )

    simulation_only = data.get(
        "simulation_only"
    )

    physical_transport = data.get(
        "physical_transport"
    )


    if (
        virtual_fixture
        and
        physical_microphone
    ):

        raise HTTPException(
            status_code=500,
            detail=(
                "CONFLICTING_MICROPHONE_SOURCE"
            ),
        )


    if virtual_fixture:

        if (
            simulation_only is not True
            or
            physical_microphone is not False
            or
            physical_transport is not False
        ):

            raise HTTPException(
                status_code=500,
                detail=(
                    "INVALID_VIRTUAL_MICROPHONE_CONTRACT"
                ),
            )


    if physical_microphone:

        if (
            simulation_only is not False
            or
            physical_transport is not True
            or
            virtual_fixture is not False
        ):

            raise HTTPException(
                status_code=500,
                detail=(
                    "INVALID_PHYSICAL_MICROPHONE_CONTRACT"
                ),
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
            bool(
                data.get(
                    "simulation_only",
                    False,
                )
            ),

        "virtual_fixture":
            bool(
                data.get(
                    "virtual_fixture",
                    False,
                )
            ),

        "physical_microphone":
            bool(
                data.get(
                    "physical_microphone",
                    False,
                )
            ),

        "physical_output":
            bool(
                data.get(
                    "physical_output",
                    False,
                )
            ),

        "physical_transport":
            bool(
                data.get(
                    "physical_transport",
                    False,
                )
            ),
    }


@router.get(
    "/telemetry"
)
def microphone_telemetry():

    data = _read()


    if data is None:

        return {
            "ok": True,
            "available": False,
            "state": "OFFLINE",
            "data": None,
            "reason": "MICROPHONE_SNAPSHOT_NOT_AVAILABLE",
            "source": "MICROPHONE",
            "simulation_only": True,
            "physical_output": False,
            "physical_transport": False,
        }


    _verify(
        data
    )


    return data
