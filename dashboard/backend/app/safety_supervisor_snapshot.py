"""Canonical frontend-facing safety supervisor snapshot.

Dashboard 02-30.
"""

from __future__ import annotations

from datetime import datetime, timezone

from .motion_ownership import (
    motion_ownership_arbiter,
)
from .motion_ownership_guard import (
    motion_ownership_guard,
)
from .operating_mode import (
    operating_mode,
)
from .physical_estop_status import (
    physical_estop_status,
)
from .safety_event_history import (
    safety_event_history,
)
from .safety_readiness_gate import (
    safety_readiness_gate,
)
from .safety_state import (
    safety_state,
)


class SafetySupervisorSnapshot:

    SCHEMA_VERSION=(
        "dashboard.safety.supervisor.v1"
    )


    def __init__(
        self,
        *,
        mode_provider=operating_mode,
        safety_provider=safety_state,
        ownership_provider=
            motion_ownership_arbiter,
        ownership_guard=
            motion_ownership_guard,
        readiness_provider=
            safety_readiness_gate,
        physical_provider=
            physical_estop_status,
        event_provider=
            safety_event_history,
    ):
        self._mode=mode_provider
        self._safety=safety_provider
        self._ownership=(
            ownership_provider
        )
        self._guard=(
            ownership_guard
        )
        self._readiness=(
            readiness_provider
        )
        self._physical=(
            physical_provider
        )
        self._events=(
            event_provider
        )


    @staticmethod
    def _now():
        return datetime.now(
            timezone.utc
        ).isoformat()


    def snapshot(self):

        readiness=(
            self._readiness.status()
        )

        mode=(
            self._mode.status()
        )

        ownership=(
            self._ownership.status()
        )

        safety=(
            self._safety.status()
        )

        physical=(
            self._physical.status()
        )

        guard=(
            self._guard.status()
        )

        events=(
            self._events.events(
                limit=20
            )
        )


        robot_mode=mode.get(
            "mode"
        )


        checks={
            "mode_matches_ownership":
                (
                    ownership.get(
                        "robot_mode"
                    )
                    == robot_mode
                ),

            "mode_matches_readiness":
                (
                    readiness.get(
                        "robot_mode"
                    )
                    == robot_mode
                ),

            "ownership_invariant_ok":
                (
                    ownership.get(
                        "invariant_ok"
                    )
                    is True
                ),

            "physical_output_disabled":
                True,
        }


        physical_payload=(
            physical.get(
                "physical",
                {},
            )
            if isinstance(
                physical,
                dict,
            )
            else {}
        )


        authority=(
            physical.get(
                "dashboard_authority",
                {},
            )
            if isinstance(
                physical,
                dict,
            )
            else {}
        )


        checks[
            "dashboard_estop_clear_forbidden"
        ]=(
            authority.get(
                "can_clear_physical_estop"
            )
            is False
        )


        checks[
            "dashboard_estop_reset_forbidden"
        ]=(
            authority.get(
                "can_reset_physical_estop_latch"
            )
            is False
        )


        if (
            physical_payload.get(
                "estop_asserted"
            )
            is None
        ):
            checks[
                "physical_unknown_preserved"
            ]=(
                readiness.get(
                    "physical_estop_asserted"
                )
                is None
            )

        else:
            checks[
                "physical_unknown_preserved"
            ]=True


        return {
            "schema_version":
                self.SCHEMA_VERSION,

            "timestamp":
                self._now(),

            "mode":
                "simulation",

            "physical_output":
                False,

            "robot_mode":
                mode,

            "safety":
                safety,

            "physical_estop":
                physical,

            "motion_ownership":
                ownership,

            "motion_ownership_guard":
                guard,

            "readiness":
                readiness,

            "event_history":
                events,

            "consistency_checks":
                checks,

            "snapshot_consistent":
                all(
                    checks.values()
                ),

            "warning":(
                "software supervisory snapshot only; "
                "physical safety remains independent "
                "and unvalidated"
            ),
        }


safety_supervisor_snapshot=(
    SafetySupervisorSnapshot()
)
