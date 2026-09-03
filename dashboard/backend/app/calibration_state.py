"""Backend calibration safety state machine.

This module gates dashboard calibration commands.

Current state flow:

    DISABLED
        |
        | enter()
        v
    READY
        |
        | select_joint()
        v
    CALIBRATING
        |
        | exit()
        v
    DISABLED

This is currently a SOFTWARE/SIMULATION safety layer.

It does NOT replace:
- physical E-stop,
- motor-controller safety,
- ros2_control limits,
- actuator torque/current limits,
- physical joint limits.
"""

from __future__ import annotations

from enum import Enum
from threading import RLock

from .joint_limits import JOINT_NAMES


class CalibrationState(str, Enum):
    DISABLED = "DISABLED"
    READY = "READY"
    CALIBRATING = "CALIBRATING"


class CalibrationStateMachine:
    """Thread-safe backend calibration state machine."""

    def __init__(self):
        self._lock = RLock()

        self._state = CalibrationState.DISABLED
        self._selected_joint: str | None = None
        self._transition_count = 0


    @property
    def state(self) -> CalibrationState:
        with self._lock:
            return self._state


    @property
    def selected_joint(self) -> str | None:
        with self._lock:
            return self._selected_joint


    def status(self) -> dict:
        with self._lock:
            return {
                "state": self._state.value,
                "selected_joint": self._selected_joint,
                "command_allowed": (
                    self._state
                    == CalibrationState.CALIBRATING
                    and self._selected_joint is not None
                ),
                "transition_count": self._transition_count,
            }


    def enter(self) -> dict:
        """DISABLED -> READY."""

        with self._lock:
            previous = self._state

            if self._state != CalibrationState.DISABLED:
                return {
                    "accepted": False,
                    "previous_state": previous.value,
                    "state": self._state.value,
                    "selected_joint": self._selected_joint,
                    "reason": (
                        "calibration enter requires "
                        "DISABLED state"
                    ),
                }

            self._state = CalibrationState.READY
            self._selected_joint = None
            self._transition_count += 1

            return {
                "accepted": True,
                "previous_state": previous.value,
                "state": self._state.value,
                "selected_joint": None,
                "reason": "calibration backend entered READY state",
            }


    def select_joint(
        self,
        joint: str,
    ) -> dict:
        """READY -> CALIBRATING for exactly one joint."""

        with self._lock:
            previous = self._state

            if joint not in JOINT_NAMES:
                return {
                    "accepted": False,
                    "previous_state": previous.value,
                    "state": self._state.value,
                    "selected_joint": self._selected_joint,
                    "reason": f"unknown joint: {joint}",
                }

            if self._state != CalibrationState.READY:
                return {
                    "accepted": False,
                    "previous_state": previous.value,
                    "state": self._state.value,
                    "selected_joint": self._selected_joint,
                    "reason": (
                        "joint selection requires "
                        "READY state"
                    ),
                }

            self._state = CalibrationState.CALIBRATING
            self._selected_joint = joint
            self._transition_count += 1

            return {
                "accepted": True,
                "previous_state": previous.value,
                "state": self._state.value,
                "selected_joint": joint,
                "reason": (
                    f"calibration enabled for {joint}"
                ),
            }


    def can_command(
        self,
        joint: str,
    ) -> tuple[bool, str]:
        """Check whether a joint command is currently permitted."""

        with self._lock:
            if self._state != CalibrationState.CALIBRATING:
                return (
                    False,
                    (
                        "calibration command rejected: "
                        f"state is {self._state.value}; "
                        "CALIBRATING required"
                    ),
                )

            if self._selected_joint != joint:
                return (
                    False,
                    (
                        "calibration command rejected: "
                        f"selected joint is "
                        f"{self._selected_joint}, "
                        f"not {joint}"
                    ),
                )

            return (
                True,
                "calibration state permits command",
            )


    def exit(self) -> dict:
        """READY/CALIBRATING -> DISABLED.

        EXIT is intentionally idempotent:
        calling exit while already DISABLED remains safe.
        """

        with self._lock:
            previous = self._state
            previous_joint = self._selected_joint

            if self._state == CalibrationState.DISABLED:
                return {
                    "accepted": True,
                    "previous_state": previous.value,
                    "state": CalibrationState.DISABLED.value,
                    "selected_joint": None,
                    "previous_joint": None,
                    "reason": "calibration already disabled",
                }

            self._state = CalibrationState.DISABLED
            self._selected_joint = None
            self._transition_count += 1

            return {
                "accepted": True,
                "previous_state": previous.value,
                "state": self._state.value,
                "selected_joint": None,
                "previous_joint": previous_joint,
                "reason": "calibration backend disabled",
            }


calibration_state = CalibrationStateMachine()
