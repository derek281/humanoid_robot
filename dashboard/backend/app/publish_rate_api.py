from __future__ import annotations

import json
from pathlib import Path
import time


STATUS_PATH = Path(
    "/tmp/humanoid_dashboard/"
    "publish_rates.json"
)


TOPICS = {
    "realsense":
        "/perception/debug_image",

    "lidar":
        "/lidar/scan",

    "imu":
        "/pelvis_imu_broadcaster/imu",

    "joint":
        "/joint_states",
}


def _offline_item(
    topic: str,
):

    return {
        "topic":
            topic,

        "online":
            False,

        "rate_hz":
            0.0,

        "age_sec":
            None,

        "message_count":
            0,
    }


def _offline_response(
    reason: str,
):

    return {
        "schema_version":
            "humanoid.dashboard.publish_rates.v1",

        "online":
            False,

        "reason":
            reason,

        "items": {
            key:
                _offline_item(
                    topic
                )
            for (
                key,
                topic,
            ) in TOPICS.items()
        },
    }


def publish_rate_status():

    if not STATUS_PATH.exists():

        return _offline_response(
            "PUBLISH_RATE_SNAPSHOT_NOT_AVAILABLE"
        )


    try:

        payload = json.loads(
            STATUS_PATH.read_text()
        )

    except Exception:

        return _offline_response(
            "INVALID_PUBLISH_RATE_SNAPSHOT"
        )


    timestamp = float(
        payload.get(
            "timestamp_unix",
            0.0,
        )
    )


    snapshot_age_sec = max(
        0.0,
        time.time()
        -
        timestamp,
    )



    if snapshot_age_sec > 3.0:

        response = _offline_response(
            "PUBLISH_RATE_MONITOR_OFFLINE"
        )

        response[
            "snapshot_age_sec"
        ] = snapshot_age_sec

        return response


    payload[
        "online"
    ] = True

    payload[
        "snapshot_age_sec"
    ] = snapshot_age_sec

    return payload
