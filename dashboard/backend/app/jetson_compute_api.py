"""Dashboard 02-69 virtual Jetson Orin NX compute API."""

from __future__ import annotations

import json
from pathlib import Path
import time

from fastapi import (
    APIRouter,
    HTTPException,
)


router = APIRouter(
    prefix="/api/compute/jetson",
    tags=[
        "compute",
        "jetson",
    ],
)


SNAPSHOT_PATH = Path(
    "/tmp/humanoid_dashboard/jetson_compute.json"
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
                "invalid_jetson_compute_snapshot:"
                +
                type(exc).__name__
            ),
        ) from exc


def _verify(
    data,
):

    if (
        data.get("simulation_only")
        is not True
        or
        data.get("physical_jetson")
        is not False
        or
        data.get("host_metrics")
        is not False
        or
        data.get("actuator_authority")
        is not False
        or
        data.get("physical_output")
        is not False
        or
        data.get("physical_transport")
        is not False
    ):

        raise HTTPException(
            status_code=500,
            detail="UNSAFE_JETSON_COMPUTE_CONTRACT",
        )


@router.get(
    "/status"
)
def jetson_status():

    data = _read()


    if data is None:

        return {
            "ok": False,
            "online": False,
            "simulation_only": True,
            "physical_jetson": False,
            "host_metrics": False,
            "actuator_authority": False,
            "physical_output": False,
            "physical_transport": False,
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


    result = dict(
        data
    )


    result["ok"] = True

    result["online"] = (
        age
        <
        1.5
    )

    result["age_sec"] = age


    return result


@router.get(
    "/telemetry"
)
def jetson_telemetry():

    data = _read()


    if data is None:

        raise HTTPException(
            status_code=503,
            detail="JETSON_COMPUTE_SNAPSHOT_NOT_AVAILABLE",
        )


    _verify(
        data
    )


    return data
