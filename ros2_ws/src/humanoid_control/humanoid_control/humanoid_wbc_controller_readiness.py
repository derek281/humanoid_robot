"""Fail-closed ROS 2 controller readiness authority for Humanoid WBC.

Layer 05-05.12.

The authority considers the configured position controller ready only
when a fresh controller_manager snapshot reports exactly that controller
in state "active".

Missing service data, stale data, a missing controller, or any state
other than "active" fails closed.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable


@dataclass(frozen=True)
class ControllerReadinessDecision:
    controller_ready: bool
    status_fresh: bool
    controller_present: bool
    controller_state: str
    reason: str


class HumanoidWbcControllerReadiness:

    def __init__(
        self,
        *,
        controller_name: str,
        status_timeout_sec: float,
    ) -> None:

        name = str(
            controller_name
        ).strip()

        if not name:
            raise ValueError(
                "controller_name must not be empty"
            )

        timeout = float(
            status_timeout_sec
        )

        if (
            not math.isfinite(timeout)
            or timeout <= 0.0
        ):
            raise ValueError(
                "status_timeout_sec must be finite and > 0"
            )

        self._controller_name = name
        self._status_timeout_sec = timeout

        self._receive_time_sec = None
        self._controllers = {}


    @staticmethod
    def _valid_time(
        value: float,
    ) -> float:

        result = float(value)

        if not math.isfinite(result):
            raise ValueError(
                "time must be finite"
            )

        return result


    def update(
        self,
        *,
        controllers: Iterable[tuple[str, str]],
        receive_time_sec: float,
    ) -> None:

        now = self._valid_time(
            receive_time_sec
        )

        snapshot = {}

        for name, state in controllers:

            controller_name = str(
                name
            ).strip()

            controller_state = str(
                state
            ).strip().lower()

            if not controller_name:
                continue

            snapshot[
                controller_name
            ] = controller_state

        self._controllers = snapshot
        self._receive_time_sec = now


    def evaluate(
        self,
        *,
        now_sec: float,
    ) -> ControllerReadinessDecision:

        now = self._valid_time(
            now_sec
        )

        if self._receive_time_sec is None:

            return ControllerReadinessDecision(
                controller_ready=False,
                status_fresh=False,
                controller_present=False,
                controller_state="",
                reason="NO_CONTROLLER_MANAGER_STATUS",
            )


        age = (
            now
            - self._receive_time_sec
        )

        fresh = (
            math.isfinite(age)
            and age >= 0.0
            and age <= self._status_timeout_sec
        )


        if not fresh:

            return ControllerReadinessDecision(
                controller_ready=False,
                status_fresh=False,
                controller_present=False,
                controller_state="",
                reason="CONTROLLER_MANAGER_STATUS_STALE",
            )


        if (
            self._controller_name
            not in self._controllers
        ):

            return ControllerReadinessDecision(
                controller_ready=False,
                status_fresh=True,
                controller_present=False,
                controller_state="",
                reason="POSITION_CONTROLLER_MISSING",
            )


        state = self._controllers[
            self._controller_name
        ]

        if state != "active":

            return ControllerReadinessDecision(
                controller_ready=False,
                status_fresh=True,
                controller_present=True,
                controller_state=state,
                reason=(
                    "POSITION_CONTROLLER_"
                    + (
                        state.upper()
                        if state
                        else "STATE_UNKNOWN"
                    )
                ),
            )


        return ControllerReadinessDecision(
            controller_ready=True,
            status_fresh=True,
            controller_present=True,
            controller_state="active",
            reason="READY",
        )
