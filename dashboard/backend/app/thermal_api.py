"""Dashboard thermal-safety observation API."""

from __future__ import annotations

import json
from pathlib import Path
import time

from fastapi import (
    APIRouter,
    HTTPException,
)


router = APIRouter(
    prefix="/api/thermal",
    tags=[
        "thermal",
        "dashboard-observation",
    ],
)


SNAPSHOT_PATH = Path(
    "/tmp/humanoid_dashboard/thermal_status.json"
)


@router.get("/status")
def thermal_status():

    if not SNAPSHOT_PATH.exists():

        return {
            "ok": False,
            "online": False,
            "thermal_status_name": "OFFLINE",
            "warning_sources": [],
            "critical_sources": [],
            "invalid_sources": [],
            "source_results": {},
            "dashboard_only": True,
            "trajectory_gate_integration": False,
            "controller_activation": False,
            "physical_output_control": False,
        }

    try:
        data = json.loads(
            SNAPSHOT_PATH.read_text()
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "invalid_thermal_snapshot:"
                + type(exc).__name__
            ),
        ) from exc

    if (
        data.get("dashboard_only") is not True
        or
        data.get("trajectory_gate_integration") is not False
        or
        data.get("controller_activation") is not False
        or
        data.get("physical_output_control") is not False
    ):
        raise HTTPException(
            status_code=500,
            detail="UNSAFE_THERMAL_DASHBOARD_CONTRACT",
        )

    timestamp = float(
        data.get(
            "dashboard_received_timestamp_unix",
            0.0,
        )
    )

    age = max(
        0.0,
        time.time() - timestamp,
    )

    result = dict(data)

    result["ok"] = True
    result["online"] = age < 2.0
    result["age_sec"] = age

    return result
