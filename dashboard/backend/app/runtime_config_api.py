"""Dashboard 02-73 runtime configuration API."""

from __future__ import annotations

from typing import Optional

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
)

from pydantic import BaseModel

from app.ops_store import (
    config_versions,
    current_config,
    save_config,
)


router = APIRouter(
    prefix="/api/config",
    tags=[
        "configuration",
    ],
)


class RuntimeConfigUpdate(BaseModel):

    frontend_poll_ms: Optional[int] = None

    fault_refresh_ms: Optional[int] = None

    distributed_stale_after_sec: Optional[float] = None

    history_limit: Optional[int] = None

    simulation_only: Optional[bool] = None

    physical_output: Optional[bool] = None

    physical_transport: Optional[bool] = None


def _validate(
    config,
):

    # ========================================================
    # Immutable Dashboard 02 safety contract
    # ========================================================

    if (
        config.get(
            "simulation_only"
        )
        is not True
    ):

        raise HTTPException(
            status_code=400,
            detail="SIMULATION_ONLY_MUST_REMAIN_TRUE",
        )


    if (
        config.get(
            "physical_output"
        )
        is not False
    ):

        raise HTTPException(
            status_code=400,
            detail="PHYSICAL_OUTPUT_MUST_REMAIN_FALSE",
        )


    if (
        config.get(
            "physical_transport"
        )
        is not False
    ):

        raise HTTPException(
            status_code=400,
            detail="PHYSICAL_TRANSPORT_MUST_REMAIN_FALSE",
        )


    # ========================================================
    # Editable configuration bounds
    # ========================================================

    poll = int(
        config[
            "frontend_poll_ms"
        ]
    )


    if not (
        100
        <=
        poll
        <=
        10000
    ):

        raise HTTPException(
            status_code=400,
            detail="INVALID_FRONTEND_POLL_MS",
        )


    fault_poll = int(
        config[
            "fault_refresh_ms"
        ]
    )


    if not (
        250
        <=
        fault_poll
        <=
        10000
    ):

        raise HTTPException(
            status_code=400,
            detail="INVALID_FAULT_REFRESH_MS",
        )


    stale = float(
        config[
            "distributed_stale_after_sec"
        ]
    )


    if not (
        0.5
        <=
        stale
        <=
        30.0
    ):

        raise HTTPException(
            status_code=400,
            detail="INVALID_STALE_THRESHOLD",
        )


    history_limit = int(
        config[
            "history_limit"
        ]
    )


    if not (
        10
        <=
        history_limit
        <=
        500
    ):

        raise HTTPException(
            status_code=400,
            detail="INVALID_HISTORY_LIMIT",
        )


    return config


@router.get("")
def get_runtime_config():

    result = current_config()


    return {
        "ok":
            True,

        **result,
    }


@router.post("")
def update_runtime_config(
    update: RuntimeConfigUpdate,
):

    current = current_config()


    config = dict(
        current[
            "config"
        ]
    )


    changes = update.model_dump(
        exclude_none=True
    )


    config.update(
        changes
    )


    _validate(
        config
    )


    result = save_config(
        config
    )


    return {
        "ok":
            True,

        **result,
    }


@router.get(
    "/versions"
)
def get_runtime_config_versions(
    limit: int = Query(
        default=50,
        ge=1,
        le=200,
    ),
):

    return {
        "ok":
            True,

        "versions":
            config_versions(
                limit
            ),
    }
