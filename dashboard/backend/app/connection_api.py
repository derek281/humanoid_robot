"""Dashboard 02-74 backend connection and WebSocket heartbeat."""

from __future__ import annotations

import asyncio
import time

from fastapi import (
    APIRouter,
    WebSocket,
    WebSocketDisconnect,
)


router = APIRouter(
    tags=[
        "connection",
        "websocket",
    ],
)


START_MONOTONIC = time.monotonic()


@router.get(
    "/api/connection/status"
)
def connection_status():

    return {
        "ok":
            True,

        "online":
            True,

        "mode":
            "simulation",

        "uptime_sec":
            time.monotonic()
            -
            START_MONOTONIC,

        "heartbeat_interval_sec":
            1.0,

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_transport":
            False,
    }


async def health_websocket(
    websocket: WebSocket,
):

    await websocket.accept()


    sequence = 0


    try:

        while True:

            sequence += 1


            await websocket.send_json(
                {
                    "type":
                        "heartbeat",

                    "sequence":
                        sequence,

                    "timestamp_unix":
                        time.time(),

                    "backend_online":
                        True,

                    "mode":
                        "simulation",

                    "simulation_only":
                        True,

                    "physical_output":
                        False,

                    "physical_transport":
                        False,
                }
            )


            await asyncio.sleep(
                1.0
            )


    except WebSocketDisconnect:

        return


    except Exception:

        # Client may disappear without a clean WebSocket close.
        return
