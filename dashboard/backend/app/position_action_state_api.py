"""Layer 05-03 latest synchronized position-action execution state."""

from __future__ import annotations

import threading
import time

from typing import Any

from pydantic import BaseModel


class PositionActionStateRequest(
    BaseModel
):

    schema_version: str

    sequence: int

    request_id: str

    action_name: str | None = None

    stage: str

    accepted: bool

    reason: str = ""

    step_index: int | None = None

    step_count: int | None = None

    pose_id: int | None = None

    pose_name: str | None = None

    step_request_id: str | None = None

    command_joint_count: int

    execution_policy: str

    controller: str

    simulation_only: bool


_lock = threading.Lock()

_latest_state: dict[str, Any] | None = None

_latest_received_unix: float | None = None


def receive_position_action_state(
    state: PositionActionStateRequest,
):

    global _latest_state
    global _latest_received_unix


    now = time.time()


    with _lock:

        _latest_state = (
            state.model_dump()
        )

        _latest_received_unix = (
            now
        )


    return {
        "ok":
            True,

        "stored":
            True,

        "request_id":
            state.request_id,

        "sequence":
            state.sequence,

        "stage":
            state.stage,

        "received_at_unix":
            now,
    }


def get_position_action_execution_state():

    now = time.time()


    with _lock:

        state = (
            dict(
                _latest_state
            )
            if _latest_state
            is not None
            else None
        )

        received = (
            _latest_received_unix
        )


    if (
        state is None
        or received is None
    ):

        return {
            "ok":
                True,

            "available":
                False,

            "state":
                None,

            "received_at_unix":
                None,

            "age_sec":
                None,
        }


    return {
        "ok":
            True,

        "available":
            True,

        "state":
            state,

        "received_at_unix":
            received,

        "age_sec":
            max(
                0.0,
                now
                -
                received,
            ),
    }
