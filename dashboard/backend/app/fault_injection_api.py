"""Dashboard 02-76 simulation-only fault injection.

This API creates dashboard fault records only.

It does not:
- alter physical hardware
- communicate with a physical safety MCU
- clear physical E-stop
- enable physical transport
- command actuators
"""

from __future__ import annotations

from typing import Literal

from fastapi import (
    APIRouter,
    HTTPException,
)

from pydantic import BaseModel

from app.ops_store import (
    active_faults,
    update_fault,
)


router = APIRouter(
    prefix="/api/simulation/faults",
    tags=[
        "simulation",
        "fault-injection",
    ],
)


class FaultInjectionRequest(BaseModel):

    code: str

    severity: Literal[
        "WARN",
        "ERROR",
    ] = "WARN"

    summary: str

    detail: str = ""


def _validate_code(
    code: str,
):

    normalized = code.strip().upper()


    if not normalized.startswith(
        "SIM_"
    ):

        raise HTTPException(
            status_code=400,
            detail="SIMULATION_FAULT_CODE_MUST_START_WITH_SIM_",
        )


    if len(
        normalized
    ) > 80:

        raise HTTPException(
            status_code=400,
            detail="SIMULATION_FAULT_CODE_TOO_LONG",
        )


    return normalized


@router.get("")
def list_injected_faults():

    faults = [
        fault
        for fault in active_faults()
        if str(
            fault.get(
                "code",
                "",
            )
        ).startswith(
            "SIM_"
        )
    ]


    return {
        "ok":
            True,

        "active":
            faults,

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_transport":
            False,

        "physical_estop_reset":
            False,
    }


@router.post(
    "/inject"
)
def inject_fault(
    request: FaultInjectionRequest,
):

    code = _validate_code(
        request.code
    )


    update_fault(
        code=code,
        active=True,
        severity=request.severity,
        source="simulation_fault_injection",
        summary=request.summary,
        detail=request.detail,
    )


    return {
        "ok":
            True,

        "code":
            code,

        "active":
            True,

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_transport":
            False,

        "physical_estop_reset":
            False,
    }


@router.post(
    "/{code}/clear"
)
def clear_fault(
    code: str,
):

    normalized = _validate_code(
        code
    )


    existing = [
        fault
        for fault in active_faults()
        if fault.get(
            "code"
        )
        ==
        normalized
    ]


    if existing:

        current = existing[
            0
        ]


        update_fault(
            code=normalized,
            active=False,
            severity=current.get(
                "severity",
                "WARN",
            ),
            source="simulation_fault_injection",
            summary=current.get(
                "summary",
                normalized,
            ),
            detail=current.get(
                "detail",
                "",
            ),
        )


    return {
        "ok":
            True,

        "code":
            normalized,

        "active":
            False,

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_transport":
            False,

        "physical_estop_reset":
            False,
    }
