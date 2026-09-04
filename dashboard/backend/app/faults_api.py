"""Dashboard 02-71 fault summary/detail/history API."""

from __future__ import annotations

import json
from pathlib import Path
import time

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
)

from app.ops_store import (
    active_faults,
    fault_detail,
    fault_history,
    update_fault,
)


router = APIRouter(
    prefix="/api/faults",
    tags=[
        "faults",
    ],
)


SNAPSHOT_DIR = Path(
    "/tmp/humanoid_dashboard"
)


def _read_snapshot(
    name,
):

    path = (
        SNAPSHOT_DIR
        /
        name
    )


    if not path.exists():

        return None


    try:

        return json.loads(
            path.read_text()
        )

    except Exception:

        return None


def _age(
    data,
):

    if not data:

        return None


    try:

        return max(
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

    except Exception:

        return None


def _refresh():

    # ========================================================
    # Distributed health
    # ========================================================

    distributed = _read_snapshot(
        "distributed_health.json"
    )


    distributed_age = _age(
        distributed
    )


    distributed_stale = (
        distributed is None
        or
        distributed_age is None
        or
        distributed_age
        >
        3.0
    )


    update_fault(
        code="DISTRIBUTED_HEALTH_STALE",
        active=distributed_stale,
        severity="ERROR",
        source="distributed_health",
        summary="Distributed health telemetry stale",
        detail=(
            "No fresh virtual distributed-health snapshot "
            "has been received."
        ),
    )


    distributed_not_ready = (
        not distributed_stale
        and
        distributed.get(
            "overall_ready"
        )
        is not True
    )


    update_fault(
        code="DISTRIBUTED_NOT_READY",
        active=distributed_not_ready,
        severity="ERROR",
        source="distributed_health",
        summary="Distributed system not ready",
        detail=(
            str(
                distributed.get(
                    "reason",
                    "UNKNOWN",
                )
            )
            if distributed
            else
            "snapshot unavailable"
        ),
    )


    # ========================================================
    # BMS
    # ========================================================

    bms = _read_snapshot(
        "bms_telemetry.json"
    )


    bms_age = _age(
        bms
    )


    bms_stale = (
        bms is None
        or
        bms_age is None
        or
        bms_age
        >
        3.0
    )


    update_fault(
        code="BMS_TELEMETRY_STALE",
        active=bms_stale,
        severity="WARN",
        source="bms",
        summary="BMS telemetry stale",
        detail="Virtual BMS telemetry is not fresh.",
    )


    bms_bad_health = (
        not bms_stale
        and
        bms.get(
            "health"
        )
        !=
        "GOOD"
    )


    update_fault(
        code="BMS_HEALTH_FAULT",
        active=bms_bad_health,
        severity="ERROR",
        source="bms",
        summary="BMS health is not GOOD",
        detail=(
            str(
                bms.get(
                    "health"
                )
            )
            if bms
            else
            "unknown"
        ),
    )


    bms_absent = (
        not bms_stale
        and
        bms.get(
            "present"
        )
        is not True
    )


    update_fault(
        code="BATTERY_NOT_PRESENT",
        active=bms_absent,
        severity="ERROR",
        source="bms",
        summary="Battery pack not present",
        detail="BMS reports battery present=false.",
    )


def _summary():

    _refresh()


    faults = active_faults()


    counts = {
        "ERROR":
            0,

        "WARN":
            0,

        "INFO":
            0,
    }


    for fault in faults:

        severity = fault.get(
            "severity",
            "INFO",
        )


        counts[
            severity
        ] = (
            counts.get(
                severity,
                0,
            )
            +
            1
        )


    return {
        "ok":
            True,

        "active_count":
            len(
                faults
            ),

        "highest_severity":
            (
                "ERROR"
                if counts.get(
                    "ERROR",
                    0,
                )
                >
                0
                else
                (
                    "WARN"
                    if counts.get(
                        "WARN",
                        0,
                    )
                    >
                    0
                    else
                    "NONE"
                )
            ),

        "counts":
            counts,

        "active":
            faults,

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_transport":
            False,
    }


@router.get(
    "/summary"
)
def faults_summary():

    return _summary()


@router.get(
    "/history"
)
def faults_history(
    limit: int = Query(
        default=100,
        ge=1,
        le=500,
    ),
):

    _refresh()


    return {
        "ok":
            True,

        "events":
            fault_history(
                limit
            ),

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_transport":
            False,
    }


@router.get(
    "/{code}"
)
def faults_detail(
    code: str,
):

    _refresh()


    result = fault_detail(
        code
    )


    if (
        result[
            "state"
        ]
        is None
    ):

        raise HTTPException(
            status_code=404,
            detail="FAULT_CODE_NOT_FOUND",
        )


    return {
        "ok":
            True,

        "code":
            code,

        **result,

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_transport":
            False,
    }
