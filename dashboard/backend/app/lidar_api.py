"""Dashboard LiDAR browser API."""

from __future__ import annotations

import json
from pathlib import Path
import time

from fastapi import (
    APIRouter,
    HTTPException,
)

from fastapi.responses import JSONResponse


router=APIRouter(
    prefix="/api/lidar",
    tags=[
        "lidar",
    ],
)


SNAPSHOT_PATH=Path(
    "/tmp/humanoid_dashboard/lidar_scan.json"
)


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
                "invalid_lidar_snapshot:"
                +
                type(
                    exc
                ).__name__
            ),
        ) from exc


def _verify_virtual_contract(
    data,
):

    if (
        data.get(
            "simulation_only"
        )
        is not True
        or
        data.get(
            "physical_sensor"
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
            detail="UNSAFE_LIDAR_SNAPSHOT_CONTRACT",
        )


@router.get(
    "/status"
)
def lidar_status():

    data=_read_snapshot()


    if data is None:

        return {
            "ok":
                False,

            "online":
                False,

            "reason":
                "LIDAR_SNAPSHOT_NOT_AVAILABLE",

            "simulation_only":
                True,

            "physical_sensor":
                False,

            "physical_output":
                False,

            "physical_transport":
                False,
        }


    _verify_virtual_contract(
        data
    )


    age=max(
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

        "scan_mode":
            data.get(
                "scan_mode"
            ),

        "frame_id":
            data.get(
                "frame_id"
            ),

        "configured_rate_hz":
            data.get(
                "configured_rate_hz"
            ),

        "sample_count":
            data.get(
                "sample_count"
            ),

        "valid_count":
            data.get(
                "valid_count"
            ),

        "range_min_m":
            data.get(
                "range_min_m"
            ),

        "range_max_m":
            data.get(
                "range_max_m"
            ),

        "minimum_range_m":
            data.get(
                "minimum_range_m"
            ),

        "maximum_range_m":
            data.get(
                "maximum_range_m"
            ),

        "scan_endpoint":
            "/api/lidar/scan",

        "simulation_only":
            True,

        "virtual_fixture":
            True,

        "physical_sensor":
            False,

        "physical_output":
            False,

        "physical_transport":
            False,
    }


@router.get(
    "/scan"
)
def lidar_scan():

    data=_read_snapshot()


    if data is None:

        return {
            "ok": True,
            "available": False,
            "state": "OFFLINE",
            "data": None,
            "reason": "LIDAR_SNAPSHOT_NOT_AVAILABLE",
            "source": "LIDAR",
            "simulation_only": True,
            "physical_output": False,
            "physical_transport": False,
        }


    _verify_virtual_contract(
        data
    )


    return JSONResponse(
        content=data,
        headers={
            "Cache-Control":
                "no-store, no-cache, must-revalidate",

            "X-Humanoid-Simulation-Only":
                "true",

            "X-Humanoid-Physical-Sensor":
                "false",
        },
    )
