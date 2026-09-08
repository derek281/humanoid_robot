"""Real ROS 2 YOLO perception snapshot provider."""

from __future__ import annotations

import json
from datetime import (
    datetime,
    timezone,
)
from pathlib import Path
import time


SNAPSHOT_PATH = Path(
    "/tmp/humanoid_dashboard/"
    "perception_objects.json"
)

STALE_TIMEOUT_SEC = 3.0


def perception_status():

    if not SNAPSHOT_PATH.exists():

        return {
            "schema_version":
                "humanoid.dashboard.perception.v1",

            "mode":
                "ros2",

            "source":
                "ROS2_YOLO",

            "source_topic":
                "/perception/objects",

            "target_computer":
                "JETSON_ORIN_NX",

            "online":
                False,

            "overall_state":
                "NO_DATA",

            "detection_count":
                0,

            "detections":
                [],

            "objects":
                [],

            "object_detections":
                [],

            "subsystems":
                {
                    "vision": {
                        "sequence":
                            0,

                        "fresh":
                            False,

                        "available":
                            False,

                        "last_update":
                            None,

                        "payload":
                            None,

                        "virtual":
                            False,
                    }
                },

            "physical_jetson_present":
                False,

            "physical_output":
                False,

            "warning":
                "YOLO snapshot not available",
        }


    try:

        snapshot = json.loads(
            SNAPSHOT_PATH.read_text()
        )

    except Exception:

        return {
            "schema_version":
                "humanoid.dashboard.perception.v1",

            "mode":
                "ros2",

            "source":
                "ROS2_YOLO",

            "source_topic":
                "/perception/objects",

            "target_computer":
                "JETSON_ORIN_NX",

            "online":
                False,

            "overall_state":
                "INVALID_SNAPSHOT",

            "detection_count":
                0,

            "detections":
                [],

            "objects":
                [],

            "object_detections":
                [],

            "subsystems":
                {},

            "physical_jetson_present":
                False,

            "physical_output":
                False,
        }


    timestamp = float(
        snapshot.get(
            "timestamp_unix",
            0.0,
        )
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

    detections = (
        snapshot.get(
            "detections",
            []
        )
    )

    if not isinstance(
        detections,
        list,
    ):

        detections = []


    last_update = None

    if timestamp > 0.0:

        last_update = (
            datetime
            .fromtimestamp(
                timestamp,
                tz=timezone.utc,
            )
            .isoformat()
        )


    vision_payload = {
        "inference_available":
            online,

        "object_detection":
            True,

        "detection_count":
            len(
                detections
            ),

        "detections":
            detections,

        "image_width":
            snapshot.get(
                "image_width"
            ),

        "image_height":
            snapshot.get(
                "image_height"
            ),
    }


    return {
        "schema_version":
            "humanoid.dashboard.perception.v1",

        "mode":
            "ros2",

        "source":
            "ROS2_YOLO",

        "source_topic":
            "/perception/objects",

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

        "sequence":
            snapshot.get(
                "sequence",
                0,
            ),

        "frame_id":
            snapshot.get(
                "frame_id"
            ),

        "image_width":
            snapshot.get(
                "image_width"
            ),

        "image_height":
            snapshot.get(
                "image_height"
            ),

        "detection_count":
            len(
                detections
            ),

        #
        # Keep all three aliases because the existing frontend
        # normalization code already accepts these shapes.
        #
        "detections":
            detections,

        "objects":
            detections,

        "object_detections":
            detections,

        "subsystems":
            {
                "vision": {
                    "sequence":
                        snapshot.get(
                            "sequence",
                            0,
                        ),

                    "fresh":
                        online,

                    "available":
                        online,

                    "last_update":
                        last_update,

                    "payload":
                        vision_payload,

                    "virtual":
                        False,
                }
            },

        "physical_jetson_present":
            False,

        "ethernet_validated":
            False,

        "ros2_dds_validated":
            False,

        "physical_output":
            False,

        "virtual_fixture":
            False,

        "warning":
            (
                None
                if online
                else
                "YOLO perception data stale"
            ),
    }



PERCEPTION_DEBUG_PNG_PATH = Path(
    "/tmp/humanoid_dashboard/"
    "perception_debug.png"
)

PERCEPTION_DEBUG_META_PATH = Path(
    "/tmp/humanoid_dashboard/"
    "perception_debug.json"
)


def perception_debug_status():

    if not PERCEPTION_DEBUG_META_PATH.exists():

        return {
            "ok": False,
            "online": False,
            "source_topic":
                "/perception/debug_image",
            "reason":
                "PERCEPTION_DEBUG_IMAGE_NOT_AVAILABLE",
            "virtual_fixture":
                False,
        }

    try:

        metadata = json.loads(
            PERCEPTION_DEBUG_META_PATH.read_text()
        )

    except Exception:

        return {
            "ok": False,
            "online": False,
            "source_topic":
                "/perception/debug_image",
            "reason":
                "INVALID_PERCEPTION_DEBUG_METADATA",
            "virtual_fixture":
                False,
        }

    timestamp = float(
        metadata.get(
            "timestamp_unix",
            0.0,
        )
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
            age < 3.0,

        "age_sec":
            age,

        "frame_count":
            metadata.get(
                "frame_count"
            ),

        "width":
            metadata.get(
                "width"
            ),

        "height":
            metadata.get(
                "height"
            ),

        "encoding":
            metadata.get(
                "encoding"
            ),

        "frame_id":
            metadata.get(
                "frame_id"
            ),

        "source_topic":
            "/perception/debug_image",

        "frame_endpoint":
            "/api/perception/debug/frame",

        "virtual_fixture":
            False,
    }


def perception_debug_frame():

    from fastapi import HTTPException
    from fastapi.responses import FileResponse

    if not PERCEPTION_DEBUG_PNG_PATH.exists():

        raise HTTPException(
            status_code=503,
            detail=(
                "PERCEPTION_DEBUG_IMAGE_NOT_AVAILABLE"
            ),
        )

    return FileResponse(
        path=PERCEPTION_DEBUG_PNG_PATH,
        media_type="image/png",
        filename=None,
        headers={
            "Cache-Control":
                "no-store, no-cache, must-revalidate",

            "Pragma":
                "no-cache",

            "X-Humanoid-Source-Topic":
                "/perception/debug_image",

            "X-Humanoid-Virtual-Fixture":
                "false",
        },
    )
