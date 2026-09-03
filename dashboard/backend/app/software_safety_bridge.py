"""Bridge existing runtime STOP/watchdog into canonical safety state.

Dashboard 02-19

This module handles SOFTWARE operational safety only.

It does not:
- assert or clear a physical E-stop,
- reset an E-stop latch,
- force motor enable,
- override a hardware safety gate.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from threading import RLock
from typing import Any

from .safety_state import safety_state


class SoftwareSafetyBridge:
    def __init__(self):
        self._lock = RLock()

        self._last_stop_event: str | None = None
        self._last_resume_event: str | None = None
        self._last_watchdog_sync: str | None = None

        self._watchdog_source = (
            "runtime_telemetry.safety.watchdog_ok"
        )

        self._watchdog_probe_available = False
        self._watchdog_probe_reason = (
            "runtime watchdog not synchronized yet"
        )


    @staticmethod
    def _now() -> str:
        return datetime.now(
            timezone.utc
        ).isoformat()


    @staticmethod
    def _plain_payload(
        payload: Any,
    ) -> Any:

        if hasattr(payload, "model_dump"):
            return payload.model_dump()

        if hasattr(payload, "dict"):
            try:
                return payload.dict()
            except Exception:
                pass

        if isinstance(payload, dict):
            return payload

        body = getattr(
            payload,
            "body",
            None,
        )

        if isinstance(
            body,
            (bytes, bytearray),
        ):
            try:
                return json.loads(
                    body.decode("utf-8")
                )
            except Exception:
                return None

        return None


    def mark_stop(self) -> None:
        """Record an accepted SOFTWARE operational STOP."""

        with self._lock:
            safety_state.set_software_stop(
                True
            )

            self._last_stop_event = (
                self._now()
            )


    def mark_motion_resume(
        self,
        source: str,
    ) -> None:
        """Clear software STOP after an accepted resume command.

        This does not affect physical E-stop state.
        """

        with self._lock:
            safety_state.set_software_stop(
                False
            )

            self._last_resume_event = (
                self._now()
            )


    def sync_watchdog_from_telemetry(
        self,
        payload: Any,
    ) -> dict:

        plain = self._plain_payload(
            payload
        )

        if not isinstance(
            plain,
            dict,
        ):
            return self.watchdog_probe_failed(
                "runtime telemetry payload "
                "is not a mapping"
            )

        safety = plain.get(
            "safety"
        )

        if not isinstance(
            safety,
            dict,
        ):
            return self.watchdog_probe_failed(
                "runtime telemetry has no "
                "safety mapping"
            )

        value = safety.get(
            "watchdog_ok"
        )

        if not isinstance(
            value,
            bool,
        ):
            return self.watchdog_probe_failed(
                "runtime telemetry safety.watchdog_ok "
                "is unavailable"
            )

        with self._lock:

            safety_state.set_watchdog_ok(
                value
            )

            self._watchdog_probe_available = True

            self._watchdog_probe_reason = (
                "runtime watchdog synchronized"
            )

            self._last_watchdog_sync = (
                self._now()
            )

        return {
            "accepted": True,
            "watchdog_ok": value,
            "reason":
                "runtime watchdog synchronized",
        }


    def watchdog_probe_failed(
        self,
        reason: str,
    ) -> dict:
        """Fail closed if runtime watchdog cannot be observed."""

        with self._lock:

            safety_state.set_watchdog_ok(
                False
            )

            self._watchdog_probe_available = (
                False
            )

            self._watchdog_probe_reason = (
                reason
            )

            self._last_watchdog_sync = (
                self._now()
            )

        return {
            "accepted": False,
            "watchdog_ok": False,
            "reason": reason,
        }


    def status(self) -> dict:

        with self._lock:

            return {
                "stop_semantics":
                    "SOFT_OPERATIONAL_STOP",

                "physical_estop_independent":
                    True,

                "watchdog_source":
                    self._watchdog_source,

                "watchdog_probe_available":
                    self._watchdog_probe_available,

                "watchdog_probe_reason":
                    self._watchdog_probe_reason,

                "last_stop_event":
                    self._last_stop_event,

                "last_resume_event":
                    self._last_resume_event,

                "last_watchdog_sync":
                    self._last_watchdog_sync,

                "dashboard_can_clear_physical_estop":
                    False,
            }


software_safety_bridge = (
    SoftwareSafetyBridge()
)
