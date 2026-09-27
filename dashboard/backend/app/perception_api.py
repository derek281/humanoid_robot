"""
Dashboard perception API.

Consumes only the unified Jetson perception contract:

    perception_fused_result.json
    perception_fused.jpg
    perception_fused_image.json
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from fastapi import HTTPException

from fastapi.responses import (
    FileResponse,
)


RESULT_PATH = Path(
    "/tmp/humanoid_dashboard/"
    "perception_fused_result.json"
)

IMAGE_PATH = Path(
    "/tmp/humanoid_dashboard/"
    "perception_fused.jpg"
)

IMAGE_META_PATH = Path(
    "/tmp/humanoid_dashboard/"
    "perception_fused_image.json"
)


STALE_TIMEOUT_SEC = 3.0


def _read_json(
    path: Path,
):

    if not path.exists():
        return None


    try:

        return json.loads(
            path.read_text()
        )

    except Exception:
        return None


def perception_status():

    snapshot = _read_json(
        RESULT_PATH
    )


    if snapshot is None:

        return {
            "schema_version":
                "humanoid.dashboard."
                "perception-fused.v1",

            "mode":
                "ros2",

            "source":
                "JETSON_PERCEPTION_FUSION",

            "source_topic":
                "/perception/fused/result",

            "target_computer":
                "JETSON_ORIN_NX",

            "online":
                False,

            "overall_state":
                "NO_DATA",

            "active_functions":
                [],

            "overall_result":
                (
                    "No perception result "
                    "is currently available."
                ),

            "detection_count":
                0,

            "detections":
                [],

            "objects":
                [],

            "object_detections":
                [],

            "single_visual_stream":
                True,

            "warning":
                "Fused perception result not available",
        }


    timestamp = float(
        snapshot.get(
            "timestamp_unix",
            snapshot.get(
                "dashboard_received_timestamp_unix",
                0.0,
            ),
        )
        or
        0.0
    )


    age = max(
        0.0,
        time.time()
        -
        timestamp,
    )


    online = (
        age
        <
        STALE_TIMEOUT_SEC
    )


    objects = snapshot.get(
        "objects",
        []
    )


    if not isinstance(
        objects,
        list,
    ):

        objects = []


    #
    # Compatibility aliases are intentionally kept because
    # the current frontend already understands them.
    #
    return {
        **snapshot,

        "schema_version":
            snapshot.get(
                "schema_version",
                "humanoid.perception.fused.v1",
            ),

        "mode":
            "ros2",

        "source":
            "JETSON_PERCEPTION_FUSION",

        "source_topic":
            "/perception/fused/result",

        "target_computer":
            "JETSON_ORIN_NX",

        "online":
            online,

        "overall_state":
            (
                "READY"
                if online
                else
                "STALE"
            ),

        "age_sec":
            age,

        "active_functions":
            snapshot.get(
                "active_functions",
                [],
            ),

        "overall_result":
            snapshot.get(
                "overall_result",
                (
                    "No perception result "
                    "is currently available."
                ),
            ),

        "detection_count":
            len(
                objects
            ),

        "detections":
            objects,

        "objects":
            objects,

        "object_detections":
            objects,

        "single_visual_stream":
            True,

        "warning":
            (
                None
                if online
                else
                "Fused perception data stale"
            ),
    }


def perception_debug_status():

    metadata = _read_json(
        IMAGE_META_PATH
    )


    if (
        metadata is None
        or
        not IMAGE_PATH.exists()
    ):

        return {
            "ok":
                False,

            "online":
                False,

            "source_topic":
                "/perception/fused/image/compressed",

            "reason":
                "PERCEPTION_FUSED_IMAGE_NOT_AVAILABLE",

            "single_visual_stream":
                True,
        }


    timestamp = float(
        metadata.get(
            "timestamp_unix",
            0.0,
        )
        or
        0.0
    )


    age = max(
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
            STALE_TIMEOUT_SEC,

        "age_sec":
            age,

        "frame_count":
            metadata.get(
                "frame_count"
            ),

        "encoding":
            "jpeg",

        "format":
            metadata.get(
                "format",
                "jpeg",
            ),

        "frame_id":
            metadata.get(
                "frame_id"
            ),

        "jpeg_bytes":
            metadata.get(
                "jpeg_bytes"
            ),

        "source_topic":
            "/perception/fused/image/compressed",

        "frame_endpoint":
            "/api/perception/debug/frame",

        "single_visual_stream":
            True,

        "fused_overlay":
            True,
    }


def perception_debug_frame():

    if not IMAGE_PATH.exists():

        raise HTTPException(
            status_code=503,
            detail=(
                "PERCEPTION_FUSED_IMAGE_NOT_AVAILABLE"
            ),
        )


    return FileResponse(
        path=
            IMAGE_PATH,

        media_type=
            "image/jpeg",

        filename=
            None,

        headers={
            "Cache-Control":
                "no-store, no-cache, must-revalidate",

            "Pragma":
                "no-cache",

            "X-Humanoid-Source-Topic":
                "/perception/fused/image/compressed",

            "X-Humanoid-Single-Visual-Stream":
                "true",
        },
    )
