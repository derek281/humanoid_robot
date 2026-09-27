"""Dashboard 02-67 virtual BMS API.

Read-only monitoring interface.

No BMS control endpoint is exposed in Dashboard 02.
"""

from __future__ import annotations

import json
from pathlib import Path
import time

from fastapi import (
    APIRouter,
    HTTPException,
)


router = APIRouter(
    prefix="/api/bms",
    tags=[
        "bms",
    ],
)


SNAPSHOT_PATH = Path(
    "/tmp/humanoid_dashboard/bms_telemetry.json"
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
                "invalid_bms_snapshot:"
                +
                type(exc).__name__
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
            "physical_bms"
        )
        is not False
        or
        data.get(
            "physical_i2c"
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
            detail="UNSAFE_BMS_CONTRACT",
        )


@router.get(
    "/status"
)
def bms_status():

    data = _read()


    if data is None:

        return {
            "ok":
                False,

            "online":
                False,

            "simulation_only":
                True,

            "physical_bms":
                False,

            "physical_i2c":
                False,

            "physical_output":
                False,

            "physical_transport":
                False,
        }


    _verify_virtual_contract(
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

        "state":
            data.get(
                "state"
            ),

        "health":
            data.get(
                "health"
            ),

        "percentage":
            data.get(
                "percentage"
            ),

        "voltage_v":
            data.get(
                "voltage_v"
            ),

        "current_a":
            data.get(
                "current_a"
            ),

        "power_w":
            data.get(
                "power_w"
            ),

        "temperature_c":
            data.get(
                "temperature_c"
            ),

        "present":
            data.get(
                "present"
            ),

        "configured_rate_hz":
            data.get(
                "configured_rate_hz"
            ),

        "observed_rate_hz":
            data.get(
                "observed_rate_hz"
            ),

        "simulation_only":
            True,

        "virtual_fixture":
            True,

        "physical_bms":
            False,

        "physical_i2c":
            False,

        "physical_output":
            False,

        "physical_transport":
            False,
    }


@router.get(
    "/telemetry"
)
def bms_telemetry():

    data = _read()


    if data is None:

        return {
            "ok": True,
            "available": False,
            "state": "OFFLINE",
            "data": None,
            "reason": "BMS_SNAPSHOT_NOT_AVAILABLE",
            "source": "BMS",
            "simulation_only": True,
            "physical_output": False,
            "physical_transport": False,
        }


    _verify_virtual_contract(
        data
    )


    return data
