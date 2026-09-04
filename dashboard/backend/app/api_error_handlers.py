"""Dashboard 02-77 standardized API error envelope."""

from __future__ import annotations

from fastapi import (
    HTTPException,
    Request,
)

from fastapi.exceptions import (
    RequestValidationError,
)

from fastapi.responses import (
    JSONResponse,
)


def _payload(
    code,
    message,
):

    return {
        "ok":
            False,

        "error": {
            "code":
                code,

            "message":
                message,
        },

        "simulation_only":
            True,

        "physical_output":
            False,

        "physical_transport":
            False,
    }


def install_api_error_handlers(
    app,
):

    @app.exception_handler(
        HTTPException
    )
    async def dashboard_http_exception(
        request: Request,
        exc: HTTPException,
    ):

        detail = exc.detail


        if isinstance(
            detail,
            str,
        ):

            message = detail

        else:

            message = str(
                detail
            )


        return JSONResponse(
            status_code=exc.status_code,
            content=_payload(
                "HTTP_ERROR",
                message,
            ),
        )


    @app.exception_handler(
        RequestValidationError
    )
    async def dashboard_validation_exception(
        request: Request,
        exc: RequestValidationError,
    ):

        return JSONResponse(
            status_code=422,
            content=_payload(
                "VALIDATION_ERROR",
                "Request validation failed",
            ),
        )
