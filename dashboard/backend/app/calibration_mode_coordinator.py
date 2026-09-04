"""Calibration-state / operating-mode consistency coordinator.

Dashboard 02-24

The existing calibration state machine owns calibration detail:

    DISABLED
    READY
    CALIBRATING

The existing OperatingModeManager owns robot-level mode:

    IDLE
    CALIBRATION
    ACTION
    WALKING
    FAULT
    ESTOP

This coordinator keeps those two state machines consistent.

Important safety rules:
- software STOP removes calibration ownership,
- stale calibration state is removed when robot mode leaves CALIBRATION,
- orphan CALIBRATION mode is returned to IDLE,
- FAULT is never cleared here,
- ESTOP is never cleared here,
- physical E-stop is never reset here.
"""

from __future__ import annotations

from datetime import datetime, timezone
from threading import RLock

from .calibration_state import calibration_state
from .operating_mode import (
    OperatingMode,
    operating_mode,
)


class CalibrationModeCoordinator:

    def __init__(
        self,
        *,
        calibration_manager=calibration_state,
        mode_manager=operating_mode,
    ):
        self._lock = RLock()

        self._calibration = (
            calibration_manager
        )

        self._modes = (
            mode_manager
        )

        self._reconcile_count = 0
        self._stop_release_count = 0
        self._stale_state_cleanup_count = 0
        self._orphan_mode_cleanup_count = 0

        self._last_reconcile_at = None
        self._last_cleanup_reason = None


    @staticmethod
    def _now() -> str:

        return datetime.now(
            timezone.utc
        ).isoformat()


    def _calibration_status(
        self,
    ) -> dict:

        result = (
            self._calibration.status()
        )

        if not isinstance(
            result,
            dict,
        ):
            raise RuntimeError(
                "calibration_state.status() "
                "must return dict"
            )

        return result


    def _calibration_state_name(
        self,
    ) -> str:

        result = (
            self._calibration_status()
        )

        state = result.get(
            "state",
            "UNKNOWN",
        )

        if hasattr(
            state,
            "value",
        ):
            state = state.value

        return str(
            state
        )


    def _calibration_active(
        self,
    ) -> bool:

        return (
            self._calibration_state_name()
            != "DISABLED"
        )


    def _exit_calibration_state(
        self,
    ):

        for name in (
            "exit",
            "exit_calibration",
            "disable",
        ):

            fn = getattr(
                self._calibration,
                name,
                None,
            )

            if callable(fn):

                return fn()


        raise RuntimeError(
            "Calibration state manager has no "
            "exit()/exit_calibration()/disable()"
        )


    def _leave_calibration_mode(
        self,
    ):

        for name in (
            "leave_calibration",
            "end_calibration",
        ):

            fn = getattr(
                self._modes,
                name,
                None,
            )

            if callable(fn):

                return fn()


        # Compatibility fallback for the existing
        # OperatingModeManager implementation.
        transition = getattr(
            self._modes,
            "_transition",
            None,
        )

        if callable(
            transition
        ):

            return transition(
                OperatingMode.IDLE,
                "calibration ownership released",
            )


        raise RuntimeError(
            "OperatingModeManager has no "
            "calibration-release method"
        )


    def release_for_stop(
        self,
    ) -> dict:
        """Release calibration because of software STOP."""

        with self._lock:

            mode_before = (
                self._modes.status()[
                    "mode"
                ]
            )

            state_before = (
                self._calibration_state_name()
            )


            state_result = None
            mode_result = None


            if self._calibration_active():

                state_result = (
                    self._exit_calibration_state()
                )


            # Only CALIBRATION may be changed to IDLE here.
            #
            # FAULT / ESTOP are never cleared.
            if mode_before == "CALIBRATION":

                mode_result = (
                    self._leave_calibration_mode()
                )


            self._stop_release_count += 1
            self._last_cleanup_reason = (
                "software STOP"
            )
            self._last_reconcile_at = (
                self._now()
            )


            return {
                "accepted":
                    True,

                "previous_mode":
                    mode_before,

                "previous_calibration_state":
                    state_before,

                "robot_mode":
                    self._modes.status()[
                        "mode"
                    ],

                "calibration_state":
                    self._calibration_state_name(),

                "state_result":
                    state_result,

                "mode_result":
                    mode_result,

                "fault_estop_preserved":
                    mode_before
                    in (
                        "FAULT",
                        "ESTOP",
                    ),

                "physical_estop_affected":
                    False,
            }


    def reconcile(
        self,
    ) -> dict:
        """Keep calibration state and robot mode synchronized."""

        with self._lock:

            self._reconcile_count += 1
            self._last_reconcile_at = (
                self._now()
            )


            mode = (
                self._modes.status()[
                    "mode"
                ]
            )

            state = (
                self._calibration_state_name()
            )

            active = (
                state != "DISABLED"
            )


            # ------------------------------------------------
            # Stale calibration state:
            #
            # FAULT, ESTOP, WALKING, ACTION, or IDLE must
            # never retain READY/CALIBRATING software state.
            #
            # Clear calibration state only.
            # Do NOT alter the current higher-level mode.
            # ------------------------------------------------

            if (
                active
                and
                mode != "CALIBRATION"
            ):

                self._exit_calibration_state()

                self._stale_state_cleanup_count += 1

                self._last_cleanup_reason = (
                    "calibration state stale while "
                    "robot mode is "
                    + mode
                )


                return {
                    "changed":
                        True,

                    "reason":
                        self._last_cleanup_reason,

                    "robot_mode":
                        self._modes.status()[
                            "mode"
                        ],

                    "calibration_state":
                        self._calibration_state_name(),

                    "fault_estop_preserved":
                        mode
                        in (
                            "FAULT",
                            "ESTOP",
                        ),
                }


            # ------------------------------------------------
            # Orphan robot mode:
            #
            # CALIBRATION mode without READY/CALIBRATING
            # state is inconsistent.
            #
            # CALIBRATION -> IDLE is safe here.
            # ------------------------------------------------

            if (
                not active
                and
                mode == "CALIBRATION"
            ):

                self._leave_calibration_mode()

                self._orphan_mode_cleanup_count += 1

                self._last_cleanup_reason = (
                    "orphan CALIBRATION mode"
                )


                return {
                    "changed":
                        True,

                    "reason":
                        self._last_cleanup_reason,

                    "robot_mode":
                        self._modes.status()[
                            "mode"
                        ],

                    "calibration_state":
                        self._calibration_state_name(),

                    "fault_estop_preserved":
                        False,
                }


            return {
                "changed":
                    False,

                "reason":
                    "calibration ownership consistent",

                "robot_mode":
                    mode,

                "calibration_state":
                    state,

                "fault_estop_preserved":
                    mode
                    in (
                        "FAULT",
                        "ESTOP",
                    ),
            }


    def status(
        self,
    ) -> dict:

        reconciliation = (
            self.reconcile()
        )

        calibration = (
            self._calibration_status()
        )

        mode = (
            self._modes.status()[
                "mode"
            ]
        )


        return {
            "active":
                self._calibration_state_name()
                != "DISABLED",

            "robot_mode":
                mode,

            "calibration":
                calibration,

            "consistent":
                (
                    (
                        mode == "CALIBRATION"
                        and
                        self._calibration_state_name()
                        != "DISABLED"
                    )
                    or
                    (
                        mode != "CALIBRATION"
                        and
                        self._calibration_state_name()
                        == "DISABLED"
                    )
                ),

            "reconciliation":
                reconciliation,

            "reconcile_count":
                self._reconcile_count,

            "stop_release_count":
                self._stop_release_count,

            "stale_state_cleanup_count":
                self._stale_state_cleanup_count,

            "orphan_mode_cleanup_count":
                self._orphan_mode_cleanup_count,

            "last_reconcile_at":
                self._last_reconcile_at,

            "last_cleanup_reason":
                self._last_cleanup_reason,

            "physical_output":
                False,

            "physical_estop_clear_authority":
                False,

            "physical_estop_reset_authority":
                False,
        }


calibration_mode_coordinator = (
    CalibrationModeCoordinator()
)
