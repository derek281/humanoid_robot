"""Canonical software-fault to operating-mode bridge.

Dashboard 02-20

ERROR and CRITICAL software faults force the dashboard
operating mode to FAULT.

WARN records a warning but does not automatically force FAULT.

Explicit software fault recovery can return FAULT -> IDLE,
but it can NEVER clear ESTOP.
"""

from __future__ import annotations

from datetime import datetime, timezone
from threading import RLock

from .operating_mode import (
    OperatingMode,
    OperatingModeManager,
    operating_mode,
)

from .safety_state import (
    FaultSeverity,
    SafetyStateManager,
    safety_state,
)


class SoftwareFaultBridge:

    def __init__(
        self,
        *,
        safety_manager:
            SafetyStateManager = safety_state,

        mode_manager:
            OperatingModeManager = operating_mode,
    ):
        self._lock = RLock()

        self._safety = (
            safety_manager
        )

        self._modes = (
            mode_manager
        )

        self._last_fault_event = None
        self._last_clear_event = None


    @staticmethod
    def _now() -> str:

        return datetime.now(
            timezone.utc
        ).isoformat()


    def set_fault(
        self,
        severity: str | FaultSeverity,
        *,
        code: str | None = None,
        message: str | None = None,
    ) -> dict:

        with self._lock:

            try:
                severity_value = (
                    FaultSeverity(severity)
                )

            except ValueError:

                try:
                    severity_value = (
                        FaultSeverity(
                            str(severity).upper()
                        )
                    )

                except ValueError:

                    return {
                        "accepted": False,
                        "reason": (
                            "unsupported software fault "
                            f"severity: {severity}"
                        ),
                    }


            if severity_value == FaultSeverity.OK:

                return {
                    "accepted": False,
                    "reason": (
                        "use clear_fault() for "
                        "software fault recovery"
                    ),
                }


            self._safety.set_fault(
                severity_value,
                code=code,
                message=message,
            )


            mode_result = None


            if severity_value in (
                FaultSeverity.ERROR,
                FaultSeverity.CRITICAL,
            ):

                mode_result = (
                    self._modes.enter_fault(
                        message
                        or code
                        or (
                            "software "
                            + severity_value.value
                            + " fault"
                        )
                    )
                )


            self._last_fault_event = (
                self._now()
            )


            return {
                "accepted": True,
                "severity":
                    severity_value.value,

                "code":
                    code,

                "message":
                    message,

                "robot_mode":
                    self._modes.status()["mode"],

                "mode_transition":
                    mode_result,

                "physical_estop_affected":
                    False,
            }


    def clear_fault(self) -> dict:
        """Clear SOFTWARE fault state only.

        This may perform FAULT -> IDLE.

        It cannot clear ESTOP.
        """

        with self._lock:

            mode_before = (
                self._modes.status()["mode"]
            )


            self._safety.clear_software_fault()


            mode_result = (
                self._modes.recover_fault()
            )


            self._last_clear_event = (
                self._now()
            )


            return {
                "accepted":
                    mode_result["accepted"],

                "previous_mode":
                    mode_before,

                "robot_mode":
                    self._modes.status()["mode"],

                "mode_transition":
                    mode_result,

                "physical_estop_affected":
                    False,

                "reason":
                    mode_result["reason"],
            }


    def status(self) -> dict:

        with self._lock:

            canonical = (
                self._safety.status()
            )

            return {
                "fault":
                    canonical[
                        "software"
                    ][
                        "fault"
                    ],

                "software_operational_allowed":
                    canonical[
                        "software"
                    ][
                        "operational_allowed"
                    ],

                "robot_mode":
                    self._modes.status()[
                        "mode"
                    ],

                "last_fault_event":
                    self._last_fault_event,

                "last_clear_event":
                    self._last_clear_event,

                "physical_estop_independent":
                    True,

                "dashboard_can_clear_physical_estop":
                    False,
            }


software_fault_bridge = (
    SoftwareFaultBridge()
)
