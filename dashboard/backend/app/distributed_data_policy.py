"""Distributed Jetson data freshness policy.

Dashboard 02-41.

Runs entirely inside WSL2.

This policy blocks future perception-dependent autonomy when
the virtual/future Jetson or required perception data is stale.

It does NOT:
- clear/set physical E-stop,
- bypass NanoPC command interlocks,
- directly command hardware,
- claim physical deployment validation.
"""

from __future__ import annotations

from .distributed_health import (
    distributed_health,
)

from .virtual_jetson_perception import (
    virtual_jetson_perception,
)


class DistributedDataPolicy:

    SCHEMA_VERSION=(
        "humanoid.distributed-data-policy.v1"
    )


    def __init__(
        self,
        *,
        health_provider=
            distributed_health,

        perception_provider=
            virtual_jetson_perception,
    ):

        self._health=(
            health_provider
        )

        self._perception=(
            perception_provider
        )


    def status(self):

        health=(
            self._health.status()
        )

        perception=(
            self._perception.status()
        )


        jetson=(
            health[
                "jetson_orin_nx"
            ]
        )


        jetson_state=(
            jetson[
                "state"
            ]
        )


        required_names=(
            perception[
                "required_for_autonomy"
            ]
        )


        subsystem_status=(
            perception[
                "subsystems"
            ]
        )


        stale_required=[
            name

            for name
            in required_names

            if subsystem_status[
                name
            ][
                "state"
            ]=="STALE"
        ]


        missing_required=[
            name

            for name
            in required_names

            if subsystem_status[
                name
            ][
                "state"
            ]=="NO_DATA"
        ]


        blockers=[]


        if jetson_state in (
            "NOT_CONNECTED",
            "STALE",
        ):

            state=(
                "COMMUNICATION_LOSS"
            )

            blockers.append(
                "JETSON_COMMUNICATION_UNAVAILABLE"
            )


        elif stale_required:

            state=(
                "PERCEPTION_STALE"
            )

            blockers.append(
                "REQUIRED_PERCEPTION_STALE"
            )


        elif missing_required:

            state=(
                "PERCEPTION_UNAVAILABLE"
            )

            blockers.append(
                "REQUIRED_PERCEPTION_MISSING"
            )


        elif (
            perception[
                "required_for_autonomy_fresh"
            ]
            is True
        ):

            state="READY"


        else:

            state=(
                "PERCEPTION_UNAVAILABLE"
            )

            blockers.append(
                "PERCEPTION_NOT_READY"
            )


        autonomy_allowed=(
            state=="READY"
        )


        return {
            "schema_version":
                self.SCHEMA_VERSION,

            "mode":
                "simulation",

            "state":
                state,

            "jetson_state":
                jetson_state,

            "autonomy_allowed":
                autonomy_allowed,

            "perception_dependent_motion_allowed":
                autonomy_allowed,

            "blockers":
                blockers,

            "stale_required_subsystems":
                stale_required,

            "missing_required_subsystems":
                missing_required,

            "nanopc_control_authority_preserved":
                True,

            "nanopc_safety_authority_preserved":
                True,

            "software_stop_remains_available":
                True,

            "jetson_direct_actuator_authority":
                False,

            "browser_direct_actuator_authority":
                False,

            "forces_robot_fault":
                False,

            "forces_physical_estop":
                False,

            "physical_estop_affected":
                False,

            "physical_output":
                False,

            "physical_network_validated":
                False,

            "health":
                health,

            "perception":
                perception,

            "warning":(
                "WSL2 simulation policy only; "
                "real Jetson communication-loss "
                "behavior requires physical validation"
            ),
        }


distributed_data_policy=(
    DistributedDataPolicy()
)
