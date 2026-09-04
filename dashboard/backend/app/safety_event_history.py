"""Bounded software safety event history.

Dashboard 02-28.

This history records changes in supervisory software state.
It is not a physical safety log and does not validate hardware.
"""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from threading import RLock

from .motion_ownership import motion_ownership_arbiter
from .operating_mode import operating_mode
from .physical_estop_status import physical_estop_status
from .safety_state import safety_state


class SafetyEventHistory:

    def __init__(
        self,
        *,
        safety_manager=safety_state,
        mode_manager=operating_mode,
        ownership_provider=motion_ownership_arbiter,
        physical_provider=physical_estop_status,
        max_entries: int = 256,
    ):
        self._lock = RLock()

        self._safety = safety_manager
        self._modes = mode_manager
        self._ownership = ownership_provider
        self._physical = physical_provider

        self._max_entries = max_entries
        self._events = deque(
            maxlen=max_entries
        )

        self._last_snapshot = None
        self._sequence = 0


    @staticmethod
    def _now():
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

        nested = status.get(
            "physical"
        )

        if isinstance(
            nested,
            dict,
        ):
            return nested

        return status


    def snapshot(self) -> dict:

        safety = self._safety.status()
        mode = self._modes.status()
        ownership = (
            self._ownership.status()
        )

        try:
            physical_status = (
                self._physical.status()
            )

        except Exception as exc:
            physical_status = {
                "physical": {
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
            }

        physical = (
            self._physical_payload(
                physical_status
            )
        )

        software = safety.get(
            "software",
            {},
        )

        fault = software.get(
            "fault",
            {},
        )

        return {
            "robot_mode":
                mode.get(
                    "mode"
                ),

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

            "fault_severity":
                fault.get(
                    "severity"
                ),

            "fault_code":
                fault.get(
                    "code"
                ),

            "active_motion_owners":
                list(
                    ownership.get(
                        "active_owners",
                        [],
                    )
                ),

            "active_motion_owner_count":
                ownership.get(
                    "active_count"
                ),

            "motion_ownership_invariant_ok":
                ownership.get(
                    "invariant_ok"
                ),

            "physical_estop_asserted":
                physical.get(
                    "estop_asserted"
                ),

            "physical_estop_latched":
                physical.get(
                    "estop_latched"
                ),

            "physical_output":
                False,
        }


    def capture(
        self,
        *,
        source: str,
    ) -> dict:

        with self._lock:

            current = self.snapshot()

            if self._last_snapshot is None:

                changes = {
                    key: {
                        "previous":
                            None,
                        "current":
                            value,
                    }
                    for key,value
                    in current.items()
                }

                event_type = (
                    "INITIAL_STATE"
                )

            else:

                changes = {}

                for key,value in (
                    current.items()
                ):

                    previous = (
                        self._last_snapshot.get(
                            key
                        )
                    )

                    if previous != value:

                        changes[key] = {
                            "previous":
                                previous,
                            "current":
                                value,
                        }

                event_type = (
                    "STATE_TRANSITION"
                )


            self._last_snapshot = (
                current
            )


            if not changes:

                return {
                    "recorded":
                        False,

                    "reason":
                        "no safety-state change",
                }


            self._sequence += 1


            event = {
                "sequence":
                    self._sequence,

                "timestamp":
                    self._now(),

                "event_type":
                    event_type,

                "source":
                    source,

                "changes":
                    changes,

                "state":
                    current,

                "physical_output":
                    False,
            }


            self._events.append(
                event
            )


            return {
                "recorded":
                    True,

                "event":
                    event,
            }


    def events(
        self,
        *,
        limit: int = 50,
    ) -> dict:

        with self._lock:

            limit = max(
                1,
                min(
                    int(limit),
                    self._max_entries,
                ),
            )

            values = list(
                self._events
            )

            selected = (
                values[-limit:]
            )


            return {
                "count":
                    len(values),

                "returned":
                    len(selected),

                "max_entries":
                    self._max_entries,

                "latest_sequence":
                    self._sequence,

                "events":
                    selected,

                "physical_output":
                    False,

                "warning":(
                    "software supervisory audit "
                    "history only"
                ),
            }


    def status(self) -> dict:

        with self._lock:

            return {
                "count":
                    len(
                        self._events
                    ),

                "max_entries":
                    self._max_entries,

                "latest_sequence":
                    self._sequence,

                "initialized":
                    self._last_snapshot
                    is not None,

                "physical_output":
                    False,
            }


safety_event_history = (
    SafetyEventHistory()
)
