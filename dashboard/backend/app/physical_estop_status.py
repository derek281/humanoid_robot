"""Read-only physical E-stop status interface.

Dashboard 02-18
----------------

This module defines the dashboard-side data contract for future
Layer 02-13 physical E-stop feedback.

CURRENT STATE
-------------
No physical E-stop feedback transport is connected yet.

Therefore:
- feedback_available = False
- validated = False
- all physical hardware state values = None / UNKNOWN

IMPORTANT SAFETY BOUNDARY
-------------------------
This interface intentionally exposes no methods for:

- clearing a physical E-stop,
- resetting a physical E-stop latch,
- forcing motor enable,
- overriding a hardware safety gate.

Physical reset/enable authority remains outside the dashboard.
"""

from __future__ import annotations

from threading import RLock


class PhysicalEstopStatusInterface:
    """Read-only status provider for Layer 02-13."""

    def __init__(self):
        self._lock = RLock()


    def status(self) -> dict:
        """Return the current physical E-stop feedback state.

        None means UNKNOWN.

        None must never be interpreted as False, deasserted,
        enabled, closed, or otherwise physically safe.
        """

        with self._lock:

            return {
                "source": {
                    "layer": "02-13",

                    "interface":
                        "physical_estop_feedback",

                    "connection":
                        "NOT_CONNECTED",

                    "transport":
                        "UNBOUND",

                    "feedback_available":
                        False,

                    "validated":
                        False,

                    "last_update":
                        None,
                },

                "quality":
                    "UNKNOWN",

                "physical": {
                    "feedback_available":
                        False,

                    "validated":
                        False,

                    "estop_asserted":
                        None,

                    "estop_latched":
                        None,

                    "estop_reset_permitted":
                        None,

                    "motor_enable_feedback":
                        None,

                    "motor_safety_gate_closed":
                        None,
                },

                "dashboard_authority": {
                    "can_clear_physical_estop":
                        False,

                    "can_reset_physical_estop_latch":
                        False,

                    "can_force_motor_enable":
                        False,

                    "can_override_motor_safety_gate":
                        False,
                },
            }


physical_estop_status = (
    PhysicalEstopStatusInterface()
)
