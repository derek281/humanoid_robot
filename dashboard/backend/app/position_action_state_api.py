"""Latest synchronized position-action execution state."""

from __future__ import annotations

import json
import os
import threading
import time

from typing import Any

from pydantic import BaseModel


SNAPSHOT_PATH = (
    "/tmp/humanoid_dashboard/"
    "position_action_state.json"
)


class PositionActionStateRequest(BaseModel):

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

    public_action: str | None = None

    active: bool = False

    cancel_requested: bool = False

    simulation_only: bool | None = None


_lock = threading.Lock()

_latest_state: dict[str, Any] | None = None
_latest_received_unix: float | None = None


def _read_snapshot():
    try:
        stat = os.stat(SNAPSHOT_PATH)

        with open(
            SNAPSHOT_PATH,
            "r",
            encoding="utf-8",
        ) as handle:
            state = json.load(handle)

        if not isinstance(state, dict):
            return None, None

        return state, stat.st_mtime

    except (
        FileNotFoundError,
        json.JSONDecodeError,
        OSError,
    ):
        return None, None


def receive_position_action_state(
    state: PositionActionStateRequest,
):

    global _latest_state
    global _latest_received_unix

    now = time.time()

    with _lock:
        _latest_state = state.model_dump()
        _latest_received_unix = now

    return {
        "ok": True,
        "stored": True,
        "request_id": state.request_id,
        "sequence": state.sequence,
        "stage": state.stage,
        "received_at_unix": now,
    }


def get_position_action_execution_state():

    now = time.time()

    with _lock:
        memory_state = (
            dict(_latest_state)
            if _latest_state is not None
            else None
        )

        memory_received = (
            _latest_received_unix
        )

    snapshot_state, snapshot_received = (
        _read_snapshot()
    )

    # Use whichever copy is newest.
    if (
        snapshot_state is not None
        and snapshot_received is not None
        and (
            memory_received is None
            or snapshot_received > memory_received
        )
    ):
        state = snapshot_state
        received = snapshot_received
        source = "ros_snapshot"

    else:
        state = memory_state
        received = memory_received
        source = "http_cache"

    if state is None or received is None:
        return {
            "ok": True,
            "available": False,
            "state": None,
            "received_at_unix": None,
            "age_sec": None,
            "source": None,
        }

    return {
        "ok": True,
        "available": True,
        "state": state,
        "received_at_unix": received,
        "age_sec": max(
            0.0,
            now - received,
        ),
        "source": source,
    }
