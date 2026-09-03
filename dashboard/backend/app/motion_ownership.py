"""Unified motion-ownership arbitration.

Dashboard 02-25

Combines the three software motion owners:

- CALIBRATION
- ACTION
- WALKING

Primary invariant:

    active motion owner count <= 1

The active owner must also agree with the current
OperatingModeManager mode.

FAULT and ESTOP must never coexist with an active
motion owner.

This module does not command hardware and cannot clear
or reset a physical E-stop.
"""

from __future__ import annotations

from threading import RLock

from .action_execution_mode import (
    action_execution_mode_owner,
)

from .calibration_mode_coordinator import (
    calibration_mode_coordinator,
)

from .operating_mode import (
    operating_mode,
)

from .walking_execution_mode import (
    walking_execution_mode_owner,
)


class MotionOwnershipArbiter:

    OWNER_TO_MODE = {
        "CALIBRATION":
            "CALIBRATION",

        "ACTION":
            "ACTION",

        "WALKING":
            "WALKING",
    }


    MODE_TO_OWNER = {
        value:key
        for key,value
        in OWNER_TO_MODE.items()
    }


    def __init__(
        self,
        *,
        calibration_provider=
            calibration_mode_coordinator,

        action_provider=
            action_execution_mode_owner,

        walking_provider=
            walking_execution_mode_owner,

        mode_manager=
            operating_mode,
    ):
        self._lock = RLock()

        self._calibration = (
            calibration_provider
        )

        self._action = (
            action_provider
        )

        self._walking = (
            walking_provider
        )

        self._modes = (
            mode_manager
        )


    @staticmethod
    def _status(
        provider,
    ) -> dict:

        result = provider.status()

        if not isinstance(
            result,
            dict,
        ):
            raise RuntimeError(
                "motion ownership provider "
                "must return dict"
            )

        return result


    def status(
        self,
    ) -> dict:

        with self._lock:

            calibration = self._status(
                self._calibration
            )

            action = self._status(
                self._action
            )

            walking = self._status(
                self._walking
            )


            mode = (
                self._modes.status()[
                    "mode"
                ]
            )


            owners = {
                "CALIBRATION": {
                    "active":
                        bool(
                            calibration.get(
                                "active",
                                False,
                            )
                        ),

                    "expected_mode":
                        "CALIBRATION",

                    "status":
                        calibration,
                },

                "ACTION": {
                    "active":
                        bool(
                            action.get(
                                "active",
                                False,
                            )
                        ),

                    "expected_mode":
                        "ACTION",

                    "status":
                        action,
                },

                "WALKING": {
                    "active":
                        bool(
                            walking.get(
                                "active",
                                False,
                            )
                        ),

                    "expected_mode":
                        "WALKING",

                    "status":
                        walking,
                },
            }


            active_owners = [
                name
                for name,data
                in owners.items()
                if data["active"]
            ]


            active_count = len(
                active_owners
            )


            exclusive = (
                active_count <= 1
            )


            expected_owner = (
                self.MODE_TO_OWNER.get(
                    mode
                )
            )


            if active_count == 0:

                owner_matches_mode = (
                    expected_owner is None
                )

            elif active_count == 1:

                owner_matches_mode = (
                    active_owners[0]
                    == expected_owner
                )

            else:

                owner_matches_mode = False


            fault_estop_owner_free = (
                not (
                    mode
                    in (
                        "FAULT",
                        "ESTOP",
                    )
                    and
                    active_count > 0
                )
            )


            invariant_ok = (
                exclusive
                and
                owner_matches_mode
                and
                fault_estop_owner_free
            )


            if invariant_ok:

                reason = (
                    "motion ownership invariant "
                    "satisfied"
                )

            else:

                problems = []


                if not exclusive:

                    problems.append(
                        "multiple active "
                        "motion owners"
                    )


                if not owner_matches_mode:

                    problems.append(
                        "motion owner does not "
                        "match robot mode"
                    )


                if not fault_estop_owner_free:

                    problems.append(
                        "FAULT/ESTOP contains "
                        "active motion owner"
                    )


                reason = "; ".join(
                    problems
                )


            return {
                "robot_mode":
                    mode,

                "owners":
                    owners,

                "active_owners":
                    active_owners,

                "active_count":
                    active_count,

                "expected_owner_for_mode":
                    expected_owner,

                "exclusive":
                    exclusive,

                "owner_matches_mode":
                    owner_matches_mode,

                "fault_estop_owner_free":
                    fault_estop_owner_free,

                "invariant_ok":
                    invariant_ok,

                "reason":
                    reason,

                "physical_output":
                    False,

                "physical_estop_clear_authority":
                    False,

                "physical_estop_reset_authority":
                    False,

                "motor_safety_gate_override_authority":
                    False,
            }


motion_ownership_arbiter = (
    MotionOwnershipArbiter()
)
