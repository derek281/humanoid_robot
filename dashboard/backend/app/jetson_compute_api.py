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
    """
    Accept canonical Jetson compute telemetry in either
    virtual or physical mode.

    Jetson must never have actuator authority.
    """

    if not isinstance(data, dict):
        raise HTTPException(
            status_code=500,
            detail="INVALID_JETSON_COMPUTE_PAYLOAD",
        )

    mode = str(
        data.get("mode", "")
    ).strip().lower()

    common_safe = (
        data.get("actuator_authority") is False
        and
        data.get("physical_output") is False
        and
        data.get("host_metrics") is True
    )

    virtual_safe = (
        mode == "virtual"
        and
        data.get("simulation_only") is True
        and
        data.get("physical_jetson") is False
        and
        data.get("physical_transport") is False
    )

    physical_safe = (
        mode == "physical"
        and
        data.get("simulation_only") is False
        and
        data.get("physical_jetson") is True
        and
        data.get("physical_transport") is True
    )

    if not (
        common_safe
        and
        (
            virtual_safe
            or
            physical_safe
        )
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

        return {
            "ok": True,
            "available": False,
            "state": "OFFLINE",
            "data": None,
            "reason": "JETSON_COMPUTE_SNAPSHOT_NOT_AVAILABLE",
            "source": "JETSON_COMPUTE",
            "simulation_only": True,
            "physical_output": False,
            "physical_transport": False,
        }


    _verify(
        data
    )


    return data
