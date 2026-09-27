"""Dashboard 02-61 RealSense RGB browser API."""

from __future__ import annotations

import json
from pathlib import Path
import time

from fastapi import (
    APIRouter,
    HTTPException,
)

from fastapi.responses import FileResponse


router=APIRouter(
    prefix="/api/realsense/rgb",
    tags=[
        "realsense-rgb",
    ],
)


PNG_PATH=Path(
    "/tmp/humanoid_dashboard/realsense_rgb.png"
)


META_PATH=Path(
    "/tmp/humanoid_dashboard/realsense_rgb.json"
)


@router.get(
    "/status"
)
OFFLINE_FRAME_PATH = (
    Path(__file__).parent
    / "static"
    / "realsense_rgb_offline.png"
)


def rgb_status():

    if not META_PATH.exists():

        return {
            "ok":
                False,

            "online":
                False,

            "reason":
                "RGB_SNAPSHOT_NOT_AVAILABLE",

            "simulation_only":
                True,

            "physical_camera":
                False,

            "physical_output":
                False,

            "physical_transport":
                False,
        }


    try:

        data=json.loads(
            META_PATH.read_text()
        )


    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=(
                "invalid_rgb_metadata:"
                +
                type(
                    exc
                ).__name__
            ),
        ) from exc


    timestamp=float(
        data.get(
            "timestamp_unix",
            0.0,
        )
    )


    age=max(
        0.0,
        time.time()
        -
        timestamp,
    )


    return {
        "ok":
            True,

        "online":
            age
            <
            3.0,

        "age_sec":
            age,

        "frame_count":
            data.get(
                "frame_count"
            ),

        "width":
            data.get(
                "width"
            ),

        "height":
            data.get(
                "height"
            ),

        "encoding":
            data.get(
                "encoding"
            ),

        "source_topic":
            data.get(
                "source_topic"
            ),

        "frame_endpoint":
            "/api/realsense/rgb/frame",

        "simulation_only":
            True,

        "virtual_fixture":
            True,

        "physical_camera":
            False,

        "physical_output":
            False,

        "physical_transport":
            False,
    }


@router.get(
    "/frame"
)
def rgb_frame():

    if not PNG_PATH.exists():

        return FileResponse(
            path=OFFLINE_FRAME_PATH,
            media_type="image/png",
            filename=None,
            headers={
                "Cache-Control":
                    "no-store, no-cache, must-revalidate",

                "Pragma":
                    "no-cache",

                "X-Humanoid-Source-State":
                    "OFFLINE",

                "X-Humanoid-Source":
                    "REALSENSE_RGB",

                "X-Humanoid-Placeholder":
                    "true",
            },
        )


    return FileResponse(
        path=PNG_PATH,
        media_type="image/png",
        filename=None,
        headers={
            "Cache-Control":
                "no-store, no-cache, must-revalidate",

            "Pragma":
                "no-cache",

            "X-Humanoid-Simulation-Only":
                "true",

            "X-Humanoid-Physical-Camera":
                "false",
        },
    )
