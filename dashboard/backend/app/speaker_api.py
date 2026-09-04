"""Dashboard virtual speaker REST API.

Dashboard 02 simulation-only interface.

Provides:
- GET  /api/speaker/status
- POST /api/speaker/control

The backend only communicates with the virtual ROS speaker topic.

It does not:
- access ALSA hardware
- access physical speakers
- enable physical transport
- enable physical output
"""

from __future__ import annotations

import json
from pathlib import Path
import shlex
import subprocess
import time
from typing import Literal, Optional

from fastapi import (
    APIRouter,
    HTTPException,
)

from pydantic import (
    BaseModel,
    Field,
)


router = APIRouter(
    prefix="/api/speaker",
    tags=[
        "speaker",
    ],
)


SNAPSHOT_PATH = Path(
    "/tmp/humanoid_dashboard/speaker_state.json"
)


ROS_WORKSPACE = (
    "/home/member1/robot_project/"
    "humanoid_robot/ros2_ws"
)


CONTROL_TOPIC = (
    "/dashboard_bridge/virtual/speaker/control"
)


class SpeakerControlRequest(BaseModel):

    action: Literal[
        "SET_GAIN",
        "MUTE",
        "UNMUTE",
        "PLAY_TEST_TONE",
        "STOP",
    ]

    gain: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )


def _read_snapshot():

    if not SNAPSHOT_PATH.exists():

        raise HTTPException(
            status_code=503,
            detail="SPEAKER_SNAPSHOT_NOT_AVAILABLE",
        )


    try:

        return json.loads(
            SNAPSHOT_PATH.read_text()
        )


    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=(
                "INVALID_SPEAKER_SNAPSHOT:"
                +
                type(exc).__name__
            ),
        ) from exc


def _verify_virtual_contract(
    data,
):

    checks = {

        "simulation_only":
            data.get(
                "simulation_only"
            )
            is True,

        "virtual_fixture":
            data.get(
                "virtual_fixture"
            )
            is True,

        "physical_speaker":
            data.get(
                "physical_speaker"
            )
            is False,

        "physical_output":
            data.get(
                "physical_output"
            )
            is False,

        "physical_transport":
            data.get(
                "physical_transport"
            )
            is False,
    }


    if not all(
        checks.values()
    ):

        raise HTTPException(
            status_code=500,
            detail="UNSAFE_SPEAKER_CONTRACT",
        )


def _snapshot_age(
    data,
):

    try:

        timestamp = float(
            data.get(
                "timestamp_unix",
                0.0,
            )
        )


    except (
        TypeError,
        ValueError,
    ):

        timestamp = 0.0


    return max(
        0.0,
        time.time()
        -
        timestamp,
    )


@router.get(
    "/status"
)
def speaker_status():

    data = _read_snapshot()


    _verify_virtual_contract(
        data
    )


    age = _snapshot_age(
        data
    )


    result = dict(
        data
    )


    result[
        "age_sec"
    ] = age


    result[
        "online"
    ] = (
        data.get(
            "online"
        )
        is True
        and
        age
        <
        3.0
    )


    result[
        "ok"
    ] = True


    return result


@router.post(
    "/control"
)
def speaker_control(
    request: SpeakerControlRequest,
):

    # --------------------------------------------------------
    # Verify virtual snapshot/safety contract BEFORE accepting
    # a command.
    # --------------------------------------------------------

    data = _read_snapshot()


    _verify_virtual_contract(
        data
    )


    if (
        request.action
        ==
        "SET_GAIN"
        and
        request.gain
        is None
    ):

        raise HTTPException(
            status_code=400,
            detail="SET_GAIN_REQUIRES_GAIN",
        )


    payload = {
        "action":
            request.action,
    }


    if request.gain is not None:

        payload[
            "gain"
        ] = float(
            request.gain
        )


    json_payload = json.dumps(
        payload,
        separators=(
            ",",
            ":",
        ),
    )


    # std_msgs/String accepts JSON-formatted YAML as its
    # command-line message representation.
    ros_message = json.dumps(
        {
            "data":
                json_payload,
        }
    )


    shell_command = (
        "source /opt/ros/humble/setup.bash"
        " && "
        f"source {ROS_WORKSPACE}/install/setup.bash"
        " && "
        "ros2 topic pub --once "
        f"{CONTROL_TOPIC} "
        "std_msgs/msg/String "
        f"{shlex.quote(ros_message)}"
    )


    try:

        result = subprocess.run(
            [
                "bash",
                "-lc",
                shell_command,
            ],
            capture_output=True,
            text=True,
            timeout=8.0,
        )


    except subprocess.TimeoutExpired as exc:

        raise HTTPException(
            status_code=504,
            detail="SPEAKER_VIRTUAL_COMMAND_TIMEOUT",
        ) from exc


    if result.returncode != 0:

        raise HTTPException(
            status_code=500,
            detail=(
                "SPEAKER_VIRTUAL_COMMAND_FAILED:"
                +
                result.stderr.strip()[
                    :300
                ]
            ),
        )


    return {
        "ok":
            True,

        "accepted":
            True,

        "action":
            request.action,

        "gain":
            request.gain,

        "simulation_only":
            True,

        "physical_speaker":
            False,

        "physical_output":
            False,

        "physical_transport":
            False,
    }
