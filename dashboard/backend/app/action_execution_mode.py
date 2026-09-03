"""Action execution operating-mode ownership.

Dashboard 02-22

An accepted action run owns OperatingMode.ACTION for the
lifetime of the synchronous action request.

The owner releases ACTION on:

- normal completion,
- request/execution failure,
- accepted dashboard software STOP.

It MUST NOT convert FAULT or ESTOP back to IDLE.
"""

from __future__ import annotations

from datetime import datetime, timezone
from threading import RLock

from .operating_mode import (
    OperatingModeManager,
    operating_mode,
)


class ActionExecutionModeOwner:

    def __init__(
        self,
        *,
        mode_manager:
            OperatingModeManager = operating_mode,
    ):
        self._lock = RLock()

        self._modes = mode_manager

        self._active_action_id = None

        self._started_at = None
        self._last_finished_at = None

        self._last_release_reason = None

        self._acquire_count = 0
        self._release_count = 0
        self._conflict_count = 0


    @staticmethod
    def _now() -> str:

        return datetime.now(
            timezone.utc
        ).isoformat()


    def _leave_action_mode(
        self,
    ) -> dict:
        """Use the operating-mode manager's ACTION release API."""

        if hasattr(
            self._modes,
            "leave_action",
        ):

            return self._modes.leave_action()


        if hasattr(
            self._modes,
            "end_action",
        ):

            return self._modes.end_action()


        raise RuntimeError(
            "OperatingModeManager has no "
            "leave_action()/end_action() method"
        )


    def acquire(
        self,
        action_id: int,
    ) -> dict:

        with self._lock:

            if (
                self._active_action_id
                is not None
            ):

                self._conflict_count += 1

                return {
                    "accepted": False,

                    "action_id":
                        action_id,

                    "active_action_id":
                        self._active_action_id,

                    "robot_mode":
                        self._modes.status()[
                            "mode"
                        ],

                    "reason":
                        "another action already owns "
                        "ACTION mode",
                }


            mode_result = (
                self._modes.begin_action()
            )


            if not mode_result[
                "accepted"
            ]:

                self._conflict_count += 1

                return {
                    "accepted": False,

                    "action_id":
                        action_id,

                    "active_action_id":
                        self._active_action_id,

                    "robot_mode":
                        self._modes.status()[
                            "mode"
                        ],

                    "reason":
                        mode_result[
                            "reason"
                        ],

                    "mode_transition":
                        mode_result,
                }


            self._active_action_id = (
                action_id
            )

            self._started_at = (
                self._now()
            )

            self._acquire_count += 1


            return {
                "accepted": True,

                "action_id":
                    action_id,

                "active_action_id":
                    action_id,

                "robot_mode":
                    self._modes.status()[
                        "mode"
                    ],

                "reason":
                    "ACTION mode acquired",

                "mode_transition":
                    mode_result,
            }


    def release(
        self,
        action_id: int,
        *,
        reason: str,
    ) -> dict:
        """Release ownership without clearing FAULT/ESTOP."""

        with self._lock:

            # STOP may already have released this action.
            if (
                self._active_action_id
                != action_id
            ):

                return {
                    "accepted": False,

                    "action_id":
                        action_id,

                    "active_action_id":
                        self._active_action_id,

                    "robot_mode":
                        self._modes.status()[
                            "mode"
                        ],

                    "reason":
                        "action ownership already released "
                        "or belongs to another action",
                }


            mode_before = (
                self._modes.status()[
                    "mode"
                ]
            )


            mode_result = None


            # Only ACTION is allowed to transition back toward
            # IDLE as part of action cleanup.
            #
            # FAULT and ESTOP are intentionally preserved.
            if mode_before == "ACTION":

                mode_result = (
                    self._leave_action_mode()
                )


            self._active_action_id = None

            self._last_finished_at = (
                self._now()
            )

            self._last_release_reason = (
                reason
            )

            self._release_count += 1


            return {
                "accepted": True,

                "action_id":
                    action_id,

                "previous_mode":
                    mode_before,

                "robot_mode":
                    self._modes.status()[
                        "mode"
                    ],

                "reason":
                    reason,

                "mode_transition":
                    mode_result,

                "fault_estop_preserved":
                    mode_before
                    in (
                        "FAULT",
                        "ESTOP",
                    ),
            }


    def release_for_stop(
        self,
        reason: str = "software STOP",
    ) -> dict:
        """Release active ACTION ownership after software STOP."""

        with self._lock:

            action_id = (
                self._active_action_id
            )


            if action_id is None:

                return {
                    "accepted": True,

                    "action_id":
                        None,

                    "robot_mode":
                        self._modes.status()[
                            "mode"
                        ],

                    "reason":
                        "no active action ownership",
                }


        # release() performs its own locking.
        return self.release(
            action_id,
            reason=reason,
        )


    def status(self) -> dict:

        with self._lock:

            return {
                "active":
                    self._active_action_id
                    is not None,

                "active_action_id":
                    self._active_action_id,

                "robot_mode":
                    self._modes.status()[
                        "mode"
                    ],

                "started_at":
                    self._started_at,

                "last_finished_at":
                    self._last_finished_at,

                "last_release_reason":
                    self._last_release_reason,

                "acquire_count":
                    self._acquire_count,

                "release_count":
                    self._release_count,

                "conflict_count":
                    self._conflict_count,

                "physical_output":
                    False,

                "physical_estop_clear_authority":
                    False,
            }


action_execution_mode_owner = (
    ActionExecutionModeOwner()
)
