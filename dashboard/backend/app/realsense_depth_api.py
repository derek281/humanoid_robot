"""Dashboard 02-62 RealSense depth browser API."""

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
    prefix="/api/realsense/depth",
    tags=[
        "realsense-depth",
    ],
)


PNG_PATH=Path(
    "/tmp/humanoid_dashboard/realsense_depth.png"
)


META_PATH=Path(
    "/tmp/humanoid_dashboard/realsense_depth.json"
)




OFFLINE_FRAME_PATH = (
    Path(__file__).parent
    / "static"
    / "realsense_depth_offline.png"
)
@router.get(
    "/status"
)
def depth_status():

    if not META_PATH.exists():

        return {
            "ok":
                False,

            "online":
                False,

            "reason":
                "DEPTH_SNAPSHOT_NOT_AVAILABLE",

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
                "invalid_depth_metadata:"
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

        "source_encoding":
            data.get(
                "source_encoding"
            ),

        "browser_encoding":
            data.get(
                "browser_encoding"
            ),

        "depth_unit":
            data.get(
                "depth_unit"
            ),

        "minimum_depth_mm":
            data.get(
                "minimum_depth_mm"
            ),

        "maximum_depth_mm":
            data.get(
                "maximum_depth_mm"
            ),

        "valid_pixels":
            data.get(
                "valid_pixels"
            ),

        "total_pixels":
            data.get(
                "total_pixels"
            ),

        "valid_ratio":
            data.get(
                "valid_ratio"
            ),

        "visualization_min_mm":
            data.get(
                "visualization_min_mm"
            ),

        "visualization_max_mm":
            data.get(
                "visualization_max_mm"
            ),

        "source_topic":
            data.get(
                "source_topic"
            ),

        "frame_endpoint":
            "/api/realsense/depth/frame",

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
def depth_frame():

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
                    "REALSENSE_DEPTH",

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
