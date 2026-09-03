"""Walking/velocity operating-mode ownership.

Dashboard 02-23

An accepted velocity command owns OperatingMode.WALKING.

Repeated velocity commands refresh the existing ownership.

Ownership is released by:
- dashboard software STOP,
- command-watchdog expiry,
- failed initial velocity request,
- transition to FAULT or ESTOP.

This is software/simulation coordination only.
"""

from __future__ import annotations

from datetime import datetime, timezone
from threading import RLock

from .operating_mode import (
    OperatingMode,
    OperatingModeManager,
    operating_mode,
)


class WalkingExecutionModeOwner:

    def __init__(
        self,
        *,
        mode_manager:
            OperatingModeManager = operating_mode,
    ):
        self._lock = RLock()

        self._modes = mode_manager

        self._active = False

        self._started_at = None
        self._last_velocity_at = None
        self._last_finished_at = None
        self._last_release_reason = None

        self._acquire_count = 0
        self._accepted_velocity_count = 0
        self._refresh_count = 0
        self._release_count = 0
        self._stop_release_count = 0
        self._watchdog_release_count = 0
        self._conflict_count = 0
        self._failed_request_release_count = 0


    @staticmethod
    def _now() -> str:

        return datetime.now(
            timezone.utc
        ).isoformat()


    def _leave_walking_mode(self) -> dict:

        if hasattr(
            self._modes,
            "leave_walking",
        ):
            return self._modes.leave_walking()


        if hasattr(
            self._modes,
            "end_walking",
        ):
            return self._modes.end_walking()


        if hasattr(
            self._modes,
            "_transition",
        ):
            return self._modes._transition(
                OperatingMode.IDLE,
                "walking ownership released",
            )


        raise RuntimeError(
            "OperatingModeManager has no "
            "walking-release method"
        )


    def prepare_velocity(self) -> dict:
        """Acquire WALKING or permit refresh of current owner."""

        with self._lock:

            mode = self._modes.status()[
                "mode"
            ]


            if self._active:

                if mode == "WALKING":

                    return {
                        "accepted": True,
                        "newly_acquired": False,
                        "robot_mode": mode,
                        "reason":
                            "existing WALKING ownership",
                    }


                # Ownership became stale because another higher
                # priority state changed the mode.
                self._active = False
                self._last_finished_at = self._now()
                self._last_release_reason = (
                    "operating mode changed to "
                    + mode
                )
                self._release_count += 1


            if mode == "WALKING":

                self._conflict_count += 1

                return {
                    "accepted": False,
                    "newly_acquired": False,
                    "robot_mode": mode,
                    "reason":
                        "WALKING mode is owned externally",
                }


            if mode != "IDLE":

                self._conflict_count += 1

                return {
                    "accepted": False,
                    "newly_acquired": False,
                    "robot_mode": mode,
                    "reason":
                        "velocity requires IDLE or "
                        "existing WALKING ownership",
                }


            result = self._modes.begin_walking()


            if not result["accepted"]:

                self._conflict_count += 1

                return {
                    "accepted": False,
                    "newly_acquired": False,
                    "robot_mode":
                        self._modes.status()["mode"],
                    "reason":
                        result["reason"],
                    "mode_transition":
                        result,
                }


            self._active = True
            self._started_at = self._now()
            self._acquire_count += 1


            return {
                "accepted": True,
                "newly_acquired": True,
                "robot_mode":
                    self._modes.status()["mode"],
                "reason":
                    "WALKING mode acquired",
                "mode_transition":
                    result,
            }


    def mark_velocity_accepted(self) -> dict:

        with self._lock:

            if (
                not self._active
                or
                self._modes.status()["mode"]
                != "WALKING"
            ):
                return {
                    "accepted": False,
                    "reason":
                        "WALKING ownership is not active",
                }


            if (
                self._accepted_velocity_count
                > 0
            ):
                self._refresh_count += 1


            self._accepted_velocity_count += 1
            self._last_velocity_at = self._now()


            return {
                "accepted": True,
                "robot_mode": "WALKING",
                "accepted_velocity_count":
                    self._accepted_velocity_count,
                "refresh_count":
                    self._refresh_count,
            }


    def release(
        self,
        *,
        reason: str,
    ) -> dict:
        """Release without clearing FAULT or ESTOP."""

        with self._lock:

            if not self._active:

                return {
                    "accepted": True,
                    "robot_mode":
                        self._modes.status()["mode"],
                    "reason":
                        "no active WALKING ownership",
                }


            mode_before = (
                self._modes.status()["mode"]
            )


            transition = None


            if mode_before == "WALKING":

                transition = (
                    self._leave_walking_mode()
                )


            self._active = False

            self._last_finished_at = (
                self._now()
            )

            self._last_release_reason = (
                reason
            )

            self._release_count += 1


            return {
                "accepted": True,
                "previous_mode":
                    mode_before,
                "robot_mode":
                    self._modes.status()["mode"],
                "reason":
                    reason,
                "mode_transition":
                    transition,
                "fault_estop_preserved":
                    mode_before
                    in (
                        "FAULT",
                        "ESTOP",
                    ),
            }


    def rollback_failed_request(self) -> dict:

        with self._lock:

            active = self._active


        if not active:

            return {
                "accepted": True,
                "reason":
                    "no WALKING ownership to rollback",
            }


        result = self.release(
            reason="velocity request failed",
        )


        with self._lock:
            self._failed_request_release_count += 1


        return result


    def release_for_stop(self) -> dict:

        with self._lock:
            active = self._active


        if not active:

            return {
                "accepted": True,
                "reason":
                    "no active WALKING ownership",
                "robot_mode":
                    self._modes.status()["mode"],
            }


        result = self.release(
            reason="software STOP",
        )


        with self._lock:
            self._stop_release_count += 1


        return result


    def release_for_watchdog(self) -> dict:

        with self._lock:
            active = self._active


        if not active:

            return {
                "accepted": True,
                "reason":
                    "no active WALKING ownership",
                "robot_mode":
                    self._modes.status()["mode"],
            }


        result = self.release(
            reason="velocity watchdog expired",
        )


        with self._lock:
            self._watchdog_release_count += 1


        return result


    def sync_watchdog(
        self,
        watchdog_sync,
    ) -> dict:

        if isinstance(
            watchdog_sync,
            dict,
        ):
            watchdog_ok = (
                watchdog_sync.get(
                    "watchdog_ok"
                )
            )

        else:
            watchdog_ok = (
                bool(watchdog_sync)
            )


        if watchdog_ok is False:

            return self.release_for_watchdog()


        return {
            "accepted": True,
            "reason":
                "watchdog does not require "
                "WALKING release",
        }


    def reconcile(self) -> dict:
        """Drop stale ownership without changing FAULT/ESTOP."""

        with self._lock:

            if not self._active:

                return {
                    "changed": False,
                    "robot_mode":
                        self._modes.status()["mode"],
                }


            mode = (
                self._modes.status()["mode"]
            )


            if mode == "WALKING":

                return {
                    "changed": False,
                    "robot_mode": mode,
                }


            self._active = False
            self._last_finished_at = self._now()
            self._last_release_reason = (
                "operating mode changed to "
                + mode
            )
            self._release_count += 1


            return {
                "changed": True,
                "robot_mode": mode,
                "reason":
                    self._last_release_reason,
            }


    def status(self) -> dict:

        self.reconcile()


        with self._lock:

            return {
                "active":
                    self._active,

                "robot_mode":
                    self._modes.status()["mode"],

                "ownership_semantics":
                    "VELOCITY_CONTROL_STREAM",

                "started_at":
                    self._started_at,

                "last_velocity_at":
                    self._last_velocity_at,

                "last_finished_at":
                    self._last_finished_at,

                "last_release_reason":
                    self._last_release_reason,

                "acquire_count":
                    self._acquire_count,

                "accepted_velocity_count":
                    self._accepted_velocity_count,

                "refresh_count":
                    self._refresh_count,

                "release_count":
                    self._release_count,

                "stop_release_count":
                    self._stop_release_count,

                "watchdog_release_count":
                    self._watchdog_release_count,

                "conflict_count":
                    self._conflict_count,

                "failed_request_release_count":
                    self._failed_request_release_count,

                "physical_output":
                    False,

                "physical_estop_clear_authority":
                    False,
            }


walking_execution_mode_owner = (
    WalkingExecutionModeOwner()
)
