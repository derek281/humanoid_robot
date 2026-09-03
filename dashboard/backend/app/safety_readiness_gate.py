"""Supervisory software safety readiness gate.

Dashboard 02-29.
"""

from __future__ import annotations

from .motion_ownership_guard import (
    motion_ownership_guard,
)
from .operating_mode import (
    operating_mode,
)
from .physical_estop_status import (
    physical_estop_status,
)
from .safety_state import (
    safety_state,
)


class SafetyReadinessGate:

    def __init__(
        self,
        *,
        safety_manager=safety_state,
        mode_manager=operating_mode,
        ownership_guard=
            motion_ownership_guard,
        physical_provider=
            physical_estop_status,
    ):
        self._safety=safety_manager
        self._modes=mode_manager
        self._ownership_guard=(
            ownership_guard
        )
        self._physical=(
            physical_provider
        )


    @staticmethod
    def _physical_payload(
        status,
    ):
        if not isinstance(
            status,
            dict,
        ):
            return {}

        nested=status.get(
            "physical"
        )

        if isinstance(
            nested,
            dict,
        ):
            return nested

        return status


    def status(self):

        canonical=(
            self._safety.status()
        )

        software=canonical.get(
            "software",
            {},
        )

        fault=software.get(
            "fault",
            {},
        )

        mode=(
            self._modes.status()
            .get("mode")
        )

        ownership_result=(
            self._ownership_guard.check()
        )

        ownership=(
            ownership_result.get(
                "ownership",
                {},
            )
        )

        try:
            physical_status=(
                self._physical.status()
            )
        except Exception:
            physical_status={}

        physical=(
            self._physical_payload(
                physical_status
            )
        )

        source=(
            physical_status.get(
                "source",
                {},
            )
            if isinstance(
                physical_status,
                dict,
            )
            else {}
        )

        asserted=physical.get(
            "estop_asserted"
        )

        latched=physical.get(
            "estop_latched"
        )

        validated=physical.get(
            "validated",
            source.get(
                "validated"
            ),
        )


        hard_blockers=[]


        if mode=="FAULT":
            hard_blockers.append(
                "ROBOT_MODE_FAULT"
            )

        elif mode=="ESTOP":
            hard_blockers.append(
                "ROBOT_MODE_ESTOP"
            )


        if fault.get(
            "severity"
        ) in (
            "ERROR",
            "CRITICAL",
        ):
            hard_blockers.append(
                "SOFTWARE_FAULT"
            )


        if software.get(
            "fall_detected"
        ) is True:
            hard_blockers.append(
                "FALL_DETECTED"
            )


        if (
            ownership_result.get(
                "healthy"
            )
            is not True
        ):
            hard_blockers.append(
                "MOTION_OWNERSHIP_UNHEALTHY"
            )


        if asserted is True:
            hard_blockers.append(
                "PHYSICAL_ESTOP_ASSERTED"
            )


        if latched is True:
            hard_blockers.append(
                "PHYSICAL_ESTOP_LATCHED"
            )


        recovery_conditions=[]


        if (
            software.get(
                "software_stop_active"
            )
            is True
        ):
            recovery_conditions.append(
                "SOFTWARE_STOP_RECOVERY_REQUIRED"
            )


        if (
            software.get(
                "watchdog_ok"
            )
            is False
        ):
            recovery_conditions.append(
                "WATCHDOG_RECOVERY_REQUIRED"
            )


        if asserted is None:
            recovery_conditions.append(
                "PHYSICAL_ESTOP_STATUS_UNKNOWN"
            )


        active_count=ownership.get(
            "active_count",
            0,
        )

        active_owners=ownership.get(
            "active_owners",
            [],
        )


        if hard_blockers:
            state="BLOCKED"

        elif mode in (
            "CALIBRATION",
            "ACTION",
            "WALKING",
        ):
            state="BUSY"

        elif (
            mode=="IDLE"
            and
            recovery_conditions
        ):
            state="RECOVERY_ONLY"

        elif mode=="IDLE":
            state="READY"

        else:
            state="BLOCKED"

            if (
                "MODE_NOT_OPERATIONAL"
                not in hard_blockers
            ):
                hard_blockers.append(
                    "MODE_NOT_OPERATIONAL"
                )


        if (
            asserted is True
            or
            latched is True
        ):
            physical_ready=False

        elif (
            validated is True
            and
            asserted is False
            and
            latched is False
        ):
            physical_ready=True

        else:
            physical_ready=None


        return {
            "state":
                state,

            "robot_mode":
                mode,

            "hard_blockers":
                hard_blockers,

            "recovery_conditions":
                recovery_conditions,

            "software_stop_active":
                software.get(
                    "software_stop_active"
                ),

            "watchdog_ok":
                software.get(
                    "watchdog_ok"
                ),

            "fall_detected":
                software.get(
                    "fall_detected"
                ),

            "fault":
                fault,

            "motion_ownership_healthy":
                ownership_result.get(
                    "healthy"
                ),

            "active_motion_owner_count":
                active_count,

            "active_motion_owners":
                active_owners,

            "new_motion_recommended":
                state=="READY",

            "velocity_recovery_path_available":
                (
                    state=="RECOVERY_ONLY"
                    and
                    not hard_blockers
                ),

            "physical_ready":
                physical_ready,

            "physical_estop_asserted":
                asserted,

            "physical_estop_latched":
                latched,

            "physical_estop_validated":
                validated,

            "physical_estop_clear_authority":
                False,

            "physical_estop_reset_authority":
                False,

            "physical_output":
                False,
        }


safety_readiness_gate=(
    SafetyReadinessGate()
)
