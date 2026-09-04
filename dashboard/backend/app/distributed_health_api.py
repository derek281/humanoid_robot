"""Dashboard 02-70 distributed-system health API."""

from __future__ import annotations

import json
from pathlib import Path
import time

from fastapi import (
    APIRouter,
    HTTPException,
)


router = APIRouter(
    prefix="/api/distributed/health",
    tags=[
        "distributed",
        "health",
    ],
)


SNAPSHOT_PATH = Path(
    "/tmp/humanoid_dashboard/distributed_health.json"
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
                "invalid_distributed_health_snapshot:"
                +
                type(exc).__name__
            ),
        ) from exc


def _verify(data):

    if (
        data.get(
            "simulation_only"
        )
        is not True
        or
        data.get(
            "physical_network"
        )
        is not False
        or
        data.get(
            "physical_nanopc"
        )
        is not False
        or
        data.get(
            "physical_jetson"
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
            detail="UNSAFE_DISTRIBUTED_HEALTH_CONTRACT",
        )


@router.get(
    "/status"
)
def distributed_health_status():

    data = _read()


    if data is None:

        return {

            "ok":
                False,

            "online":
                False,

            "overall_ready":
                False,

            "overall_state":
                "OFFLINE",

            "simulation_only":
                True,

            "physical_network":
                False,

            "physical_nanopc":
                False,

            "physical_jetson":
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
            1.5,

        "age_sec":
            age,

        "overall_ready":
            data.get(
                "overall_ready"
            ),

        "overall_state":
            data.get(
                "overall_state"
            ),

        "reason":
            data.get(
                "reason"
            ),

        "nanopc":
            data.get(
                "nanopc"
            ),

        "jetson":
            data.get(
                "jetson"
            ),

        "network":
            data.get(
                "network"
            ),

        "observed_rate_hz":
            data.get(
                "observed_rate_hz"
            ),

        "simulation_only":
            True,

        "physical_network":
            False,

        "physical_nanopc":
            False,

        "physical_jetson":
            False,

        "physical_output":
            False,

        "physical_transport":
            False,
    }


@router.get(
    "/telemetry"
)
def distributed_health_telemetry():

    data = _read()


    if data is None:

        raise HTTPException(
            status_code=503,
            detail="DISTRIBUTED_HEALTH_NOT_AVAILABLE",
        )


    _verify(
        data
    )


    return data
