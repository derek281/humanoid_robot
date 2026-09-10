"""Humanoid Dashboard speaker REST API."""

from __future__ import annotations

import json
import os
import shlex
import subprocess
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/speaker", tags=["speaker"])

SPEAKER_STATE_PATH = Path(
    os.environ.get(
        "HUMANOID_SPEAKER_STATE_PATH",
        "/tmp/humanoid_dashboard/speaker_state.json",
    )
)

ROS_SETUP = os.environ.get(
    "HUMANOID_ROS_SETUP",
    "/opt/ros/humble/setup.bash",
)

WORKSPACE_SETUP = os.environ.get(
    "HUMANOID_WORKSPACE_SETUP",
    "/home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash",
)

ROS_DOMAIN_ID = os.environ.get(
    "HUMANOID_ROS_DOMAIN_ID",
    os.environ.get("ROS_DOMAIN_ID", "20"),
)


class SpeakerGainRequest(BaseModel):
    gain: float = Field(ge=0.0, le=1.0)


class SpeakerMuteRequest(BaseModel):
    mute: bool


def _read_state() -> dict[str, Any]:
    if not SPEAKER_STATE_PATH.exists():
        raise HTTPException(
            status_code=503,
            detail=f"Speaker state unavailable: {SPEAKER_STATE_PATH}",
        )

    try:
        payload = json.loads(
            SPEAKER_STATE_PATH.read_text(encoding="utf-8")
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Invalid speaker state: {exc}",
        ) from exc

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=503,
            detail="Speaker state is not a JSON object",
        )

    return payload


def _ros_service_call(
    service_name: str,
    service_type: str,
    request_yaml: str,
) -> dict[str, Any]:
    command = (
        f"source {shlex.quote(ROS_SETUP)} && "
        f"source {shlex.quote(WORKSPACE_SETUP)} && "
        f"export ROS_DOMAIN_ID={shlex.quote(str(ROS_DOMAIN_ID))} && "
        "export ROS_LOCALHOST_ONLY=0 && "
        f"ros2 service call "
        f"{shlex.quote(service_name)} "
        f"{shlex.quote(service_type)} "
        f"{shlex.quote(request_yaml)}"
    )

    try:
        result = subprocess.run(
            ["/bin/bash", "-lc", command],
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            status_code=504,
            detail=f"Timed out calling {service_name}",
        ) from exc

    if result.returncode != 0:
        raise HTTPException(
            status_code=503,
            detail=(
                result.stderr.strip()
                or result.stdout.strip()
                or f"ROS service failed: {service_name}"
            ),
        )

    return {
        "success": True,
        "service": service_name,
        "output": result.stdout.strip(),
    }


@router.get("/state")
def speaker_state() -> dict[str, Any]:
    return _read_state()


@router.post("/gain")
def speaker_set_gain(
    request: SpeakerGainRequest,
) -> dict[str, Any]:
    result = _ros_service_call(
        "/speaker/set_gain",
        "humanoid_audio_msgs/srv/SetSpeakerGain",
        "{gain: %.6f}" % request.gain,
    )
    result["requested_gain"] = request.gain
    return result


@router.post("/mute")
def speaker_set_mute(
    request: SpeakerMuteRequest,
) -> dict[str, Any]:
    result = _ros_service_call(
        "/speaker/set_mute",
        "humanoid_audio_msgs/srv/SetSpeakerMute",
        "{mute: %s}" % ("true" if request.mute else "false"),
    )
    result["requested_mute"] = request.mute
    return result


@router.post("/stop")
def speaker_stop() -> dict[str, Any]:
    return _ros_service_call(
        "/speaker/stop",
        "std_srvs/srv/Trigger",
        "{}",
    )
