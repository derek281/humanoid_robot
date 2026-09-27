"""Virtual NanoPC T6 compute telemetry API.

Dashboard 02 simulation only.
Read-only.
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
    prefix="/api/compute/nanopc",
    tags=[
        "compute",
        "nanopc",
    ],
)


SNAPSHOT_PATH = Path(
    "/tmp/humanoid_dashboard/nanopc_compute.json"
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
                "INVALID_NANOPC_COMPUTE_SNAPSHOT:"
                +
                type(exc).__name__
            ),
        ) from exc


def _verify(
    data,
):

    schema = data.get(
        "schema_version"
    )

    # ========================================================
    # Canonical NanoPC compute monitor
    # ========================================================

    if (
        schema
        ==
        "humanoid.compute.nanopc.v1"
    ):

        if (
            data.get(
                "target"
            )
            !=
            "NanoPC T6"
        ):

            raise HTTPException(
                status_code=500,
                detail="INVALID_NANOPC_TARGET",
            )


        if (
            data.get(
                "host_metrics"
            )
            is not True
            or
            data.get(
                "virtual_fixture"
            )
            is not False
            or
            data.get(
                "physical_output"
            )
            is not False
        ):

            raise HTTPException(
                status_code=500,
                detail="UNSAFE_NANOPC_COMPUTE_CONTRACT",
            )


        # ----------------------------------------------------
        # Current WinDevPC / WSL qualification
        # ----------------------------------------------------

        development_contract = (
            data.get(
                "simulation_only"
            )
            is True
            and
            data.get(
                "physical_nanopc"
            )
            is False
            and
            data.get(
                "physical_transport"
            )
            is False
        )


        # ----------------------------------------------------
        # Future physical NanoPC T6 deployment
        # ----------------------------------------------------

        physical_contract = (
            data.get(
                "simulation_only"
            )
            is False
            and
            data.get(
                "physical_nanopc"
            )
            is True
            and
            data.get(
                "physical_transport"
            )
            is True
        )


        if not (
            development_contract
            or
            physical_contract
        ):

            raise HTTPException(
                status_code=500,
                detail="UNSAFE_NANOPC_COMPUTE_CONTRACT",
            )


        return


    # ========================================================
    # Explicit virtual fixture
    # ========================================================

    if (
        schema
        ==
        "humanoid.dashboard.virtual-nanopc-compute.v1"
    ):

        if (
            data.get(
                "simulation_only"
            )
            is not True
            or
            data.get(
                "virtual_fixture"
            )
            is not True
            or
            data.get(
                "physical_nanopc"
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
            or
            data.get(
                "host_metrics"
            )
            is not False
        ):

            raise HTTPException(
                status_code=500,
                detail="UNSAFE_NANOPC_COMPUTE_CONTRACT",
            )


        return


    raise HTTPException(
        status_code=500,
        detail="UNKNOWN_NANOPC_COMPUTE_SCHEMA",
    )


@router.get(
    "/status"
)
def nanopc_status():

    data = _read()


    if data is None:

        return {

            "ok":
                False,

            "online":
                False,

            "simulation_only":
                True,

            "physical_nanopc":
                False,

            "physical_output":
                False,

            "physical_transport":
                False,

            "host_metrics":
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
def nanopc_telemetry():

    data = _read()


    if data is None:

        return {
            "ok": True,
            "available": False,
            "state": "OFFLINE",
            "data": None,
            "reason": "NANOPC_COMPUTE_SNAPSHOT_NOT_AVAILABLE",
            "source": "NANOPC_COMPUTE",
            "simulation_only": True,
            "physical_output": False,
            "physical_transport": False,
        }


    _verify(
        data
    )


    return data
