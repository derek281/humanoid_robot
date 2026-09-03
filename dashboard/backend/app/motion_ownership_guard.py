"""Motion-ownership invariant safety guard.

Dashboard 02-26

A violation of the unified motion-ownership invariant is treated
as a canonical software safety ERROR.

Detected violations include:

- multiple active motion owners,
- owner / robot-mode mismatch,
- motion ownership surviving FAULT or ESTOP,
- malformed ownership monitor data.

The guard may force FAULT.

It MUST NOT:
- automatically clear a software fault,
- clear ESTOP,
- clear/reset a physical E-stop,
- enable physical motor output.
"""

from __future__ import annotations

from datetime import datetime, timezone
from threading import RLock

from .motion_ownership import (
    motion_ownership_arbiter,
)

from .operating_mode import (
    operating_mode,
)

from .safety_state import (
    FaultSeverity,
    safety_state,
)


class MotionOwnershipGuard:

    FAULT_CODE = (
        "MOTION_OWNERSHIP_INVARIANT"
    )


    def __init__(
        self,
        *,
        arbiter=
            motion_ownership_arbiter,

        safety_manager=
            safety_state,

        mode_manager=
            operating_mode,
    ):
        self._lock = RLock()

        self._arbiter = arbiter
        self._safety = safety_manager
        self._modes = mode_manager

        self._active_violation = False
        self._active_signature = None

        self._trip_count = 0
        self._healthy_check_count = 0

        self._last_check_at = None
        self._last_trip_at = None

        self._last_violation_codes = []
        self._last_violation_message = None
        self._last_source = None


    @staticmethod
    def _now() -> str:

        return datetime.now(
            timezone.utc
        ).isoformat()


    @staticmethod
    def _violation_codes(
        snapshot: dict,
    ) -> list[str]:

        codes=[]


        if not isinstance(
            snapshot,
            dict,
        ):

            return [
                "MONITOR_DATA_INVALID"
            ]


        if snapshot.get(
            "monitor_error"
        ):

            codes.append(
                "MONITOR_FAILURE"
            )


        active_count=(
            snapshot.get(
                "active_count"
            )
        )


        if (
            isinstance(
                active_count,
                int,
            )
            and
            active_count > 1
        ):

            codes.append(
                "MULTIPLE_ACTIVE_OWNERS"
            )


        if (
            snapshot.get(
                "exclusive"
            )
            is False
            and
            "MULTIPLE_ACTIVE_OWNERS"
            not in codes
        ):

            codes.append(
                "OWNERSHIP_NOT_EXCLUSIVE"
            )


        if (
            snapshot.get(
                "owner_matches_mode"
            )
            is False
        ):

            codes.append(
                "OWNER_MODE_MISMATCH"
            )


        if (
            snapshot.get(
                "fault_estop_owner_free"
            )
            is False
        ):

            codes.append(
                "OWNER_ACTIVE_DURING_FAULT_ESTOP"
            )


        if (
            snapshot.get(
                "invariant_ok"
            )
            is False
            and
            not codes
        ):

            codes.append(
                "INVARIANT_FALSE"
            )


        return codes


    def evaluate(
        self,
        snapshot: dict,
        *,
        source: str,
    ) -> dict:

        with self._lock:

            self._last_check_at = (
                self._now()
            )

            self._last_source = (
                source
            )


            violations = (
                self._violation_codes(
                    snapshot
                )
            )


            # ------------------------------------------------
            # Healthy ownership.
            #
            # Important:
            # this clears only the guard's ACTIVE violation
            # indicator.
            #
            # It does NOT clear canonical safety_state fault.
            # ------------------------------------------------

            if not violations:

                self._active_violation = (
                    False
                )

                self._active_signature = (
                    None
                )

                self._healthy_check_count += 1


                return {
                    "healthy":
                        True,

                    "tripped":
                        False,

                    "active_violation":
                        False,

                    "violation_codes":
                        [],

                    "robot_mode":
                        self._modes.status()[
                            "mode"
                        ],

                    "reason":
                        "motion ownership invariant healthy",

                    "software_fault_auto_cleared":
                        False,

                    "physical_estop_affected":
                        False,

                    "physical_output":
                        False,
                }


            signature=tuple(
                violations
            )


            fault=(
                self._safety.status()[
                    "software"
                ][
                    "fault"
                ]
            )


            severity=(
                fault.get(
                    "severity",
                    "OK",
                )
            )

            existing_code=(
                fault.get(
                    "code"
                )
            )


            message=(
                "Motion ownership invariant violation: "
                + ", ".join(
                    violations
                )
            )


            new_trip=(
                not self._active_violation
                or
                signature
                != self._active_signature
                or
                severity
                in (
                    "OK",
                    "WARN",
                )
            )


            # ------------------------------------------------
            # Do not downgrade an existing CRITICAL fault.
            #
            # Also avoid overwriting another unrelated ERROR.
            # ------------------------------------------------

            fault_written=False


            if (
                severity
                in (
                    "OK",
                    "WARN",
                )
                or
                existing_code
                == self.FAULT_CODE
            ):

                self._safety.set_fault(
                    FaultSeverity.ERROR,
                    code=self.FAULT_CODE,
                    message=message,
                )

                fault_written=True


            # ------------------------------------------------
            # Ensure operating mode is FAULT unless ESTOP
            # already has stronger precedence.
            # ------------------------------------------------

            mode_before=(
                self._modes.status()[
                    "mode"
                ]
            )


            mode_result=None


            if mode_before not in (
                "FAULT",
                "ESTOP",
            ):

                mode_result=(
                    self._modes.enter_fault(
                        message
                    )
                )


            self._active_violation=True
            self._active_signature=(
                signature
            )

            self._last_violation_codes=(
                list(
                    violations
                )
            )

            self._last_violation_message=(
                message
            )


            if new_trip:

                self._trip_count += 1

                self._last_trip_at=(
                    self._now()
                )


            return {
                "healthy":
                    False,

                "tripped":
                    True,

                "new_trip":
                    new_trip,

                "active_violation":
                    True,

                "violation_codes":
                    list(
                        violations
                    ),

                "fault_code":
                    self.FAULT_CODE,

                "fault_written":
                    fault_written,

                "previous_mode":
                    mode_before,

                "robot_mode":
                    self._modes.status()[
                        "mode"
                    ],

                "mode_transition":
                    mode_result,

                "reason":
                    message,

                "software_fault_auto_cleared":
                    False,

                "physical_estop_affected":
                    False,

                "physical_estop_clear_authority":
                    False,

                "physical_estop_reset_authority":
                    False,

                "physical_output":
                    False,
            }


    def check(
        self,
    ) -> dict:
        """Read current arbiter and enforce safety escalation."""

        try:

            snapshot=(
                self._arbiter.status()
            )


        except Exception as exc:

            snapshot={
                "robot_mode":
                    "UNKNOWN",

                "active_owners":
                    [],

                "active_count":
                    None,

                "exclusive":
                    False,

                "owner_matches_mode":
                    False,

                "fault_estop_owner_free":
                    False,

                "invariant_ok":
                    False,

                "monitor_error":
                    repr(
                        exc
                    ),
            }


        result=self.evaluate(
            snapshot,
            source="RUNTIME",
        )


        return {
            **result,

            "ownership":
                snapshot,
        }


    def status(
        self,
    ) -> dict:

        with self._lock:

            return {
                "active_violation":
                    self._active_violation,

                "trip_count":
                    self._trip_count,

                "healthy_check_count":
                    self._healthy_check_count,

                "last_check_at":
                    self._last_check_at,

                "last_trip_at":
                    self._last_trip_at,

                "last_violation_codes":
                    list(
                        self._last_violation_codes
                    ),

                "last_violation_message":
                    self._last_violation_message,

                "last_source":
                    self._last_source,

                "fault_code":
                    self.FAULT_CODE,

                "software_fault_auto_clear":
                    False,

                "physical_estop_clear_authority":
                    False,

                "physical_estop_reset_authority":
                    False,

                "motor_safety_gate_override_authority":
                    False,

                "physical_output":
                    False,
            }


motion_ownership_guard = (
    MotionOwnershipGuard()
)
