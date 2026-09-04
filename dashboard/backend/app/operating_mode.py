"""Authoritative dashboard robot operating-mode manager.

This is currently a SOFTWARE/SIMULATION coordination layer.

It does NOT replace:
- physical E-stop hardware,
- actuator enable/safety gates,
- ros2_control safety,
- motor-controller limits,
- physical fault-reset procedures.

The physical E-stop must never be cleared by this manager.
"""

from __future__ import annotations

from enum import Enum
from threading import RLock


class OperatingMode(str, Enum):
    BOOT = "BOOT"
    IDLE = "IDLE"
    CALIBRATION = "CALIBRATION"
    ACTION = "ACTION"
    WALKING = "WALKING"
    FAULT = "FAULT"
    ESTOP = "ESTOP"


class OperatingModeManager:
    """Thread-safe robot operating-mode authority."""

    def __init__(self):
        self._lock = RLock()

        # Current dashboard runtime already starts fully initialized.
        #
        # BOOT remains reserved for future production startup logic.
        self._mode = OperatingMode.IDLE

        self._previous_mode: OperatingMode | None = None

        self._transition_count = 0

        self._reason = (
            "dashboard simulation initialized"
        )


    @property
    def mode(self) -> OperatingMode:
        with self._lock:
            return self._mode


    def status(self) -> dict:
        with self._lock:
            return {
                "mode": self._mode.value,

                "previous_mode": (
                    self._previous_mode.value
                    if self._previous_mode is not None
                    else None
                ),

                "reason": self._reason,

                "transition_count":
                    self._transition_count,

                "operational_commands_allowed":
                    self._mode
                    not in (
                        OperatingMode.FAULT,
                        OperatingMode.ESTOP,
                    ),

                "physical_estop_clear_allowed_from_dashboard":
                    False,
            }


    def _transition(
        self,
        target: OperatingMode,
        reason: str,
    ) -> dict:

        previous = self._mode

        self._previous_mode = previous
        self._mode = target
        self._reason = reason
        self._transition_count += 1

        return {
            "accepted": True,
            "previous_mode": previous.value,
            "mode": target.value,
            "reason": reason,
        }


    def enter_calibration(self) -> dict:
        """IDLE -> CALIBRATION."""

        with self._lock:

            if self._mode != OperatingMode.IDLE:
                return {
                    "accepted": False,
                    "previous_mode":
                        self._mode.value,
                    "mode":
                        self._mode.value,
                    "reason": (
                        "CALIBRATION requires IDLE mode"
                    ),
                }

            return self._transition(
                OperatingMode.CALIBRATION,
                "calibration mode entered",
            )


    def leave_calibration(self) -> dict:
        """CALIBRATION -> IDLE.

        Repeated cleanup while IDLE is safe.

        FAULT/ESTOP are deliberately never cleared here.
        """

        with self._lock:

            if self._mode == OperatingMode.IDLE:
                return {
                    "accepted": True,
                    "previous_mode":
                        OperatingMode.IDLE.value,
                    "mode":
                        OperatingMode.IDLE.value,
                    "reason":
                        "robot already IDLE",
                }

            if self._mode != OperatingMode.CALIBRATION:
                return {
                    "accepted": False,
                    "previous_mode":
                        self._mode.value,
                    "mode":
                        self._mode.value,
                    "reason": (
                        "calibration exit cannot clear "
                        f"{self._mode.value} mode"
                    ),
                }

            return self._transition(
                OperatingMode.IDLE,
                "calibration mode exited",
            )


    def begin_action(self) -> dict:
        """IDLE -> ACTION."""

        with self._lock:

            if self._mode != OperatingMode.IDLE:
                return {
                    "accepted": False,
                    "previous_mode":
                        self._mode.value,
                    "mode":
                        self._mode.value,
                    "reason":
                        "ACTION requires IDLE mode",
                }

            return self._transition(
                OperatingMode.ACTION,
                "action execution started",
            )


    def end_action(self) -> dict:
        """ACTION -> IDLE."""

        with self._lock:

            if self._mode != OperatingMode.ACTION:
                return {
                    "accepted": False,
                    "previous_mode":
                        self._mode.value,
                    "mode":
                        self._mode.value,
                    "reason":
                        "ACTION is not active",
                }

            return self._transition(
                OperatingMode.IDLE,
                "action execution ended",
            )


    def begin_walking(self) -> dict:
        """IDLE -> WALKING."""

        with self._lock:

            if self._mode != OperatingMode.IDLE:
                return {
                    "accepted": False,
                    "previous_mode":
                        self._mode.value,
                    "mode":
                        self._mode.value,
                    "reason":
                        "WALKING requires IDLE mode",
                }

            return self._transition(
                OperatingMode.WALKING,
                "walking mode entered",
            )


    def end_walking(self) -> dict:
        """WALKING -> IDLE."""

        with self._lock:

            if self._mode != OperatingMode.WALKING:
                return {
                    "accepted": False,
                    "previous_mode":
                        self._mode.value,
                    "mode":
                        self._mode.value,
                    "reason":
                        "WALKING is not active",
                }

            return self._transition(
                OperatingMode.IDLE,
                "walking mode exited",
            )


    def enter_fault(
        self,
        reason: str,
    ) -> dict:
        """Any non-ESTOP state -> FAULT."""

        with self._lock:

            if self._mode == OperatingMode.ESTOP:
                return {
                    "accepted": False,
                    "previous_mode":
                        OperatingMode.ESTOP.value,
                    "mode":
                        OperatingMode.ESTOP.value,
                    "reason": (
                        "FAULT cannot override ESTOP"
                    ),
                }

            return self._transition(
                OperatingMode.FAULT,
                reason or "robot fault",
            )


    def recover_fault(self) -> dict:
        """Explicit SOFTWARE FAULT recovery.

        FAULT -> IDLE is permitted after software fault
        conditions have been explicitly cleared.

        This method MUST NOT clear ESTOP.
        """

        with self._lock:

            if self._mode == OperatingMode.IDLE:

                return {
                    "accepted": True,
                    "previous_mode":
                        OperatingMode.IDLE.value,
                    "mode":
                        OperatingMode.IDLE.value,
                    "reason":
                        "robot already IDLE",
                }


            if self._mode == OperatingMode.ESTOP:

                return {
                    "accepted": False,
                    "previous_mode":
                        OperatingMode.ESTOP.value,
                    "mode":
                        OperatingMode.ESTOP.value,
                    "reason": (
                        "software fault recovery "
                        "cannot clear ESTOP"
                    ),
                }


            if self._mode != OperatingMode.FAULT:

                return {
                    "accepted": False,
                    "previous_mode":
                        self._mode.value,
                    "mode":
                        self._mode.value,
                    "reason": (
                        "software fault recovery "
                        "requires FAULT mode"
                    ),
                }


            return self._transition(
                OperatingMode.IDLE,
                "software fault cleared",
            )


    def enter_estop(
        self,
        reason: str,
    ) -> dict:
        """Any state -> ESTOP.

        There is intentionally NO dashboard clear_estop()
        method.
        """

        with self._lock:

            if self._mode == OperatingMode.ESTOP:
                return {
                    "accepted": True,
                    "previous_mode":
                        OperatingMode.ESTOP.value,
                    "mode":
                        OperatingMode.ESTOP.value,
                    "reason":
                        "ESTOP already active",
                }

            return self._transition(
                OperatingMode.ESTOP,
                reason or "E-stop asserted",
            )


operating_mode = OperatingModeManager()
