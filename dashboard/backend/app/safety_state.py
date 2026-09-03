"""Canonical dashboard safety-state model.

IMPORTANT
---------
This module currently represents:

1. Software safety state
   - software STOP
   - command watchdog
   - fall detection
   - software fault severity

2. Physical safety placeholders
   - physical E-stop
   - E-stop latch
   - physical reset permission
   - motor-enable feedback
   - motor safety-gate feedback

Physical feedback is intentionally UNKNOWN until real hardware is
connected and validated.

UNKNOWN must never be treated as SAFE.

The dashboard must never:
- clear the physical E-stop,
- bypass the motor safety gate,
- claim hardware safety from simulation data.
"""

from __future__ import annotations

from enum import Enum
from threading import RLock


class FaultSeverity(str, Enum):
    OK = "OK"
    WARN = "WARN"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class SafetyStateManager:
    """Thread-safe canonical software safety-state authority."""

    def __init__(self):
        self._lock = RLock()

        # ------------------------------------------------------------
        # Software safety
        # ------------------------------------------------------------

        self._software_stop_active = False
        self._watchdog_ok = True
        self._fall_detected = False

        self._fault_severity = FaultSeverity.OK
        self._fault_code: str | None = None
        self._fault_message: str | None = None

        self._transition_count = 0


    # ==============================================================
    # Software-state helpers
    # ==============================================================

    def _software_operational_allowed(self) -> bool:
        return (
            not self._software_stop_active
            and self._watchdog_ok
            and not self._fall_detected
            and self._fault_severity
            not in (
                FaultSeverity.ERROR,
                FaultSeverity.CRITICAL,
            )
        )


    def set_software_stop(
        self,
        active: bool,
    ) -> bool:

        with self._lock:
            value = bool(active)

            if (
                self._software_stop_active
                == value
            ):
                return False

            self._software_stop_active = value
            self._transition_count += 1

            return True


    def set_watchdog_ok(
        self,
        ok: bool,
    ) -> bool:

        with self._lock:
            value = bool(ok)

            if self._watchdog_ok == value:
                return False

            self._watchdog_ok = value
            self._transition_count += 1

            return True


    def set_fall_detected(
        self,
        detected: bool,
    ) -> None:

        with self._lock:
            self._fall_detected = bool(detected)
            self._transition_count += 1


    def set_fault(
        self,
        severity: FaultSeverity,
        *,
        code: str | None = None,
        message: str | None = None,
    ) -> None:

        with self._lock:
            self._fault_severity = FaultSeverity(severity)
            self._fault_code = code
            self._fault_message = message
            self._transition_count += 1


    def clear_software_fault(
        self,
    ) -> None:
        """Clear only the SOFTWARE fault record.

        This does not clear:
        - a physical E-stop,
        - an E-stop latch,
        - a physical safety relay,
        - motor-controller faults.
        """

        with self._lock:
            self._fault_severity = FaultSeverity.OK
            self._fault_code = None
            self._fault_message = None
            self._transition_count += 1


    # ==============================================================
    # Read-only canonical payload
    # ==============================================================

    def status(self) -> dict:

        with self._lock:

            software_allowed = (
                self._software_operational_allowed()
            )

            if software_allowed:
                summary_state = (
                    "SOFTWARE_OK_PHYSICAL_UNKNOWN"
                )
            else:
                summary_state = (
                    "SOFTWARE_BLOCKED_PHYSICAL_UNKNOWN"
                )

            return {
                "software": {
                    "software_stop_active":
                        self._software_stop_active,

                    "watchdog_ok":
                        self._watchdog_ok,

                    "fall_detected":
                        self._fall_detected,

                    "fault": {
                        "severity":
                            self._fault_severity.value,

                        "code":
                            self._fault_code,

                        "message":
                            self._fault_message,
                    },

                    "operational_allowed":
                        software_allowed,
                },

                # --------------------------------------------------
                # Real physical feedback is NOT connected yet.
                #
                # None means UNKNOWN, not false.
                # --------------------------------------------------

                "physical": {
                    "feedback_available": False,
                    "validated": False,

                    "estop_asserted": None,
                    "estop_latched": None,
                    "estop_reset_permitted": None,

                    "motor_enable_feedback": None,

                    "motor_safety_gate_closed": None,
                },

                "summary": {
                    "state":
                        summary_state,

                    "software_safe":
                        software_allowed,

                    # Unknown until real physical feedback exists.
                    "physical_safe":
                        None,

                    # We deliberately cannot claim overall safety.
                    "overall_safe":
                        None,
                },

                "dashboard_authority": {
                    "can_clear_physical_estop":
                        False,

                    "can_override_motor_safety_gate":
                        False,
                },

                "transition_count":
                    self._transition_count,
            }


safety_state = SafetyStateManager()
