"""Software safety-fault recovery authorization.

Dashboard 02-27

This guard authorizes FAULT -> IDLE recovery.

Hard recovery blockers:
- robot is in ESTOP,
- robot is not currently in FAULT,
- no clearable ERROR/CRITICAL software fault exists,
- motion-ownership invariant is unhealthy,
- any motion owner remains active,
- fall detection is active,
- physical E-stop is positively asserted,
- physical E-stop latch is positively active.

Important anti-deadlock rule:

An expired command watchdog and an active software STOP are
observed and reported, but are NOT hard blockers for clearing
a software FAULT.

They remain active after fault recovery and must then be
recovered through the normal velocity-command path.

This component cannot clear/reset physical E-stop state and
cannot enable physical motor output.
"""

from __future__ import annotations

from datetime import datetime, timezone
from threading import RLock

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


class SafetyRecoveryGuard:

    def __init__(
        self,
        *,
        safety_manager=safety_state,
        mode_manager=operating_mode,
        ownership_guard=
            motion_ownership_guard,
        physical_estop_provider=
            physical_estop_status,
    ):
        self._lock=RLock()

        self._safety=(
            safety_manager
        )

        self._modes=(
            mode_manager
        )

        self._ownership_guard=(
            ownership_guard
        )

        self._physical=(
            physical_estop_provider
        )

        self._check_count=0
        self._approval_count=0
        self._denial_count=0

        self._last_check_at=None
        self._last_allowed=None
        self._last_blockers=[]
        self._last_post_recovery_conditions=[]
        self._last_reason=None


    @staticmethod
    def _now() -> str:

        return datetime.now(
            timezone.utc
        ).isoformat()


    @staticmethod
    def _physical_payload(
        status: dict,
    ) -> dict:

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


    def authorize(
        self,
    ) -> dict:

        with self._lock:

            self._check_count += 1
            self._last_check_at=(
                self._now()
            )


            mode_status=(
                self._modes.status()
            )

            robot_mode=(
                mode_status.get(
                    "mode",
                    "UNKNOWN",
                )
            )


            canonical=(
                self._safety.status()
            )

            software=(
                canonical.get(
                    "software",
                    {},
                )
            )

            fault=(
                software.get(
                    "fault",
                    {},
                )
            )

            severity=(
                fault.get(
                    "severity",
                    "OK",
                )
            )


            # --------------------------------------------
            # Current motion-ownership safety evaluation.
            # --------------------------------------------

            try:

                ownership_result=(
                    self._ownership_guard.check()
                )

            except Exception as exc:

                ownership_result={
                    "healthy":
                        False,

                    "active_violation":
                        True,

                    "ownership": {
                        "active_count":
                            None,

                        "active_owners":
                            [],

                        "invariant_ok":
                            False,
                    },

                    "reason":
                        (
                            "ownership guard exception: "
                            + repr(exc)
                        ),
                }


            ownership=(
                ownership_result.get(
                    "ownership",
                    {},
                )
            )


            active_count=(
                ownership.get(
                    "active_count"
                )
            )


            # --------------------------------------------
            # Physical E-stop status is read-only.
            # --------------------------------------------

            try:

                physical_status=(
                    self._physical.status()
                )

            except Exception as exc:

                physical_status={
                    "feedback_available":
                        False,

                    "validated":
                        False,

                    "estop_asserted":
                        None,

                    "estop_latched":
                        None,

                    "provider_error":
                        repr(exc),
                }


            physical=(
                self._physical_payload(
                    physical_status
                )
            )


            blockers=[]


            # --------------------------------------------
            # Operating-mode prerequisites.
            # --------------------------------------------

            if robot_mode=="ESTOP":

                blockers.append(
                    "ROBOT_MODE_ESTOP"
                )


            elif robot_mode!="FAULT":

                blockers.append(
                    "ROBOT_MODE_NOT_FAULT"
                )


            # --------------------------------------------
            # A real software fault must exist.
            # --------------------------------------------

            if severity not in (
                "ERROR",
                "CRITICAL",
            ):

                blockers.append(
                    "NO_CLEARABLE_SOFTWARE_FAULT"
                )


            # --------------------------------------------
            # Ownership must currently be healthy.
            # --------------------------------------------

            if (
                ownership_result.get(
                    "healthy"
                )
                is not True
            ):

                blockers.append(
                    "MOTION_OWNERSHIP_UNHEALTHY"
                )


            if (
                active_count is None
                or
                active_count != 0
            ):

                blockers.append(
                    "ACTIVE_MOTION_OWNER_PRESENT"
                )


            # --------------------------------------------
            # Fall condition is a hard blocker.
            # --------------------------------------------

            if (
                software.get(
                    "fall_detected"
                )
                is True
            ):

                blockers.append(
                    "FALL_DETECTED"
                )


            # --------------------------------------------
            # Positive physical E-stop state is a hard
            # blocker.
            #
            # UNKNOWN is NOT converted into safe.
            # In current simulation physical_output=false,
            # so UNKNOWN remains visible but does not create
            # a fake physical recovery decision.
            # --------------------------------------------

            if (
                physical.get(
                    "estop_asserted"
                )
                is True
            ):

                blockers.append(
                    "PHYSICAL_ESTOP_ASSERTED"
                )


            if (
                physical.get(
                    "estop_latched"
                )
                is True
            ):

                blockers.append(
                    "PHYSICAL_ESTOP_LATCHED"
                )


            # --------------------------------------------
            # Anti-deadlock conditions.
            #
            # These remain active after FAULT -> IDLE and
            # are recovered by the normal velocity path.
            # --------------------------------------------

            post_recovery_conditions=[]


            if (
                software.get(
                    "watchdog_ok"
                )
                is False
            ):

                post_recovery_conditions.append(
                    "VELOCITY_WATCHDOG_RECOVERY_REQUIRED"
                )


            if (
                software.get(
                    "software_stop_active"
                )
                is True
            ):

                post_recovery_conditions.append(
                    "SOFTWARE_STOP_RECOVERY_REQUIRED"
                )


            # --------------------------------------------
            # Physical UNKNOWN remains explicitly UNKNOWN.
            # --------------------------------------------

            if (
                physical.get(
                    "estop_asserted"
                )
                is None
            ):

                post_recovery_conditions.append(
                    "PHYSICAL_ESTOP_STATUS_UNKNOWN"
                )


            allowed=(
                len(blockers)==0
            )


            if allowed:

                self._approval_count += 1

                reason=(
                    "software FAULT recovery authorized"
                )

            else:

                self._denial_count += 1

                reason=(
                    "software FAULT recovery denied: "
                    + ", ".join(
                        blockers
                    )
                )


            self._last_allowed=(
                allowed
            )

            self._last_blockers=(
                list(
                    blockers
                )
            )

            self._last_post_recovery_conditions=(
                list(
                    post_recovery_conditions
                )
            )

            self._last_reason=(
                reason
            )


            return {
                "allowed":
                    allowed,

                "reason":
                    reason,

                "blockers":
                    blockers,

                "post_recovery_conditions":
                    post_recovery_conditions,

                "robot_mode":
                    robot_mode,

                "software_fault":
                    fault,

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

                "motion_ownership_healthy":
                    ownership_result.get(
                        "healthy"
                    ),

                "active_motion_owner_count":
                    active_count,

                "active_motion_owners":
                    ownership.get(
                        "active_owners",
                        [],
                    ),

                "physical_estop_asserted":
                    physical.get(
                        "estop_asserted"
                    ),

                "physical_estop_latched":
                    physical.get(
                        "estop_latched"
                    ),

                "physical_estop_validated":
                    physical.get(
                        "validated",
                        physical_status.get(
                            "validated"
                        )
                        if isinstance(
                            physical_status,
                            dict,
                        )
                        else None,
                    ),

                "physical_estop_clear_authority":
                    False,

                "physical_estop_reset_authority":
                    False,

                "motor_safety_gate_override_authority":
                    False,

                "physical_output":
                    False,
            }


    def status(
        self,
    ) -> dict:

        with self._lock:

            return {
                "check_count":
                    self._check_count,

                "approval_count":
                    self._approval_count,

                "denial_count":
                    self._denial_count,

                "last_check_at":
                    self._last_check_at,

                "last_allowed":
                    self._last_allowed,

                "last_blockers":
                    list(
                        self._last_blockers
                    ),

                "last_post_recovery_conditions":
                    list(
                        self._last_post_recovery_conditions
                    ),

                "last_reason":
                    self._last_reason,

                "watchdog_is_hard_recovery_blocker":
                    False,

                "software_stop_is_hard_recovery_blocker":
                    False,

                "fall_is_hard_recovery_blocker":
                    True,

                "physical_estop_asserted_is_blocker":
                    True,

                "physical_estop_latched_is_blocker":
                    True,

                "physical_estop_clear_authority":
                    False,

                "physical_estop_reset_authority":
                    False,

                "physical_output":
                    False,
            }


safety_recovery_guard=(
    SafetyRecoveryGuard()
)
