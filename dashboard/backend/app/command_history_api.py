"""Dashboard 02-72 command history API."""

from __future__ import annotations

from fastapi import (
    APIRouter,
    Query,
)

from app.ops_store import (
    command_history,
)


router = APIRouter(
    prefix="/api/commands",
    tags=[
        "commands",
        "audit",
    ],
)


@router.get(
    "/history"
)
def get_command_history(
    limit: int = Query(
        default=100,
        ge=1,
        le=500,
    ),
):

    return {
        "ok":
            True,

        "events":
            command_history(
                limit
            ),

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_transport":
            False,
    }
