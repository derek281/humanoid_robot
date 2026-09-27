"""Canonical distributed-system health API."""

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

        data = json.loads(
            SNAPSHOT_PATH.read_text()
        )

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=(
                "INVALID_DISTRIBUTED_HEALTH_SNAPSHOT:"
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
            detail="INVALID_DISTRIBUTED_HEALTH_SNAPSHOT",
        )

    return data


def _verify(
    data,
):

    if (
        data.get(
            "schema_version"
        )
        !=
        "humanoid.distributed.health.v1"
        or
        data.get(
            "source_mode"
        )
        !=
        "canonical"
        or
        data.get(
            "physical_output"
        )
        is not False
    ):

        raise HTTPException(
            status_code=500,
            detail="UNSAFE_DISTRIBUTED_HEALTH_CONTRACT",
        )


def _age(
    data,
):

    try:

        stamp = float(
            data.get(
                "timestamp_unix",
                0.0,
            )
        )

    except (
        TypeError,
        ValueError,
    ):

        return float(
            "inf"
        )

    return max(
        0.0,
        time.time()
        -
        stamp,
    )


@router.get(
    "/status"
)
def distributed_health_status():

    data = _read()

    if data is None:

        return {
            "ok": False,
            "online": False,
            "overall_ready": False,
            "overall_state": "OFFLINE",
            "reason": "NO_HEALTH_SNAPSHOT",
        }

    _verify(
        data
    )

    age = _age(
        data
    )

    result = dict(
        data
    )

    result[
        "ok"
    ] = True

    result[
        "online"
    ] = (
        age
        <
        1.5
    )

    result[
        "age_sec"
    ] = age

    return result


@router.get(
    "/telemetry"
)
def distributed_health_telemetry():

    data = _read()

    if data is None:

        return {
            "ok": True,
            "available": False,
            "state": "OFFLINE",
            "data": None,
            "reason": "DISTRIBUTED_HEALTH_NOT_AVAILABLE",
            "source": "DISTRIBUTED_HEALTH",
            "simulation_only": True,
            "physical_output": False,
            "physical_transport": False,
        }

    _verify(
        data
    )

    return data
