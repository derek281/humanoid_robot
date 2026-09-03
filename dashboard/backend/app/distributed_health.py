"""NanoPC T6 / Jetson Orin NX distributed health interface.

Dashboard 02-39.

Current runtime is development/simulation.

The Jetson heartbeat injection API is simulation-only.
Physical Ethernet and ROS 2 DDS health remain unvalidated.
"""

from __future__ import annotations

import time

from datetime import (
    datetime,
    timezone,
)

from threading import RLock


class DistributedHealthManager:

    def __init__(
        self,
        *,
        jetson_timeout_sec:
            float = 2.0,
    ):

        self._lock=RLock()

        self._jetson_timeout_sec=(
            float(
                jetson_timeout_sec
            )
        )

        self._jetson_last_heartbeat_monotonic=None
        self._jetson_last_heartbeat_timestamp=None

        self._jetson_heartbeat_count=0


    @staticmethod
    def _now():

        return datetime.now(
            timezone.utc
        ).isoformat()


    def inject_simulation_heartbeat(
        self,
        computer: str,
    ) -> dict:

        name=computer.upper()


        if name not in (
            "JETSON",
            "JETSON_ORIN_NX",
        ):

            return {
                "accepted":
                    False,

                "reason":
                    "only JETSON_ORIN_NX simulation heartbeat is supported",

                "simulation_only":
                    True,

                "physical_output":
                    False,
            }


        with self._lock:

            self._jetson_last_heartbeat_monotonic=(
                time.monotonic()
            )

            self._jetson_last_heartbeat_timestamp=(
                self._now()
            )

            self._jetson_heartbeat_count += 1


            return {
                "accepted":
                    True,

                "computer":
                    "JETSON_ORIN_NX",

                "heartbeat_count":
                    self._jetson_heartbeat_count,

                "timestamp":
                    self._jetson_last_heartbeat_timestamp,

                "simulation_only":
                    True,

                "physical_network_validated":
                    False,

                "physical_output":
                    False,
            }


    def jetson_status(self) -> dict:

        with self._lock:

            now=time.monotonic()


            if (
                self._jetson_last_heartbeat_monotonic
                is None
            ):

                state=(
                    "NOT_CONNECTED"
                )

                age=None

                fresh=False


            else:

                age=(
                    now
                    -
                    self._jetson_last_heartbeat_monotonic
                )

                fresh=(
                    age
                    <=
                    self._jetson_timeout_sec
                )


                if fresh:

                    state="ONLINE"

                else:

                    state="STALE"


            return {
                "computer":
                    "JETSON_ORIN_NX",

                "target_role":
                    "PERCEPTION_AND_AI_COMPUTE",

                "state":
                    state,

                "heartbeat_fresh":
                    fresh,

                "heartbeat_timeout_sec":
                    self._jetson_timeout_sec,

                "heartbeat_age_sec":
                    age,

                "last_heartbeat":
                    self._jetson_last_heartbeat_timestamp,

                "heartbeat_count":
                    self._jetson_heartbeat_count,

                "heartbeat_source":
                    "SIMULATION_INJECTION",

                "physical_connection_validated":
                    False,

                "ros2_dds_validated":
                    False,
            }


    def status(self) -> dict:

        jetson=(
            self.jetson_status()
        )


        distributed_ready=(
            jetson[
                "state"
            ]=="ONLINE"
        )


        return {
            "mode":
                "simulation",

            "physical_output":
                False,

            "runtime_host": {
                "current_environment":
                    "DEVELOPMENT_HOST",

                "target_deployment_computer":
                    "NANOPC_T6",

                "dashboard_backend_alive":
                    True,

                "nanopc_physical_identity_validated":
                    False,
            },


            "nanopc_t6": {
                "target_role":
                    "CONTROL_AND_SAFETY_AUTHORITY",

                "backend_process_alive":
                    True,

                "physical_board_validated":
                    False,

                "ros2_dds_peer_validated":
                    False,
            },


            "jetson_orin_nx":
                jetson,


            "distributed_ready":
                distributed_ready,

            "physical_deployment_ready":
                False,

            "network": {
                "ethernet_validated":
                    False,

                "ros2_dds_validated":
                    False,

                "nanopc_ip":
                    None,

                "jetson_ip":
                    None,

                "ros_domain_id":
                    None,
            },


            "authority": {
                "control":
                    "NANOPC_T6",

                "safety":
                    "NANOPC_T6",

                "perception":
                    "JETSON_ORIN_NX",

                "jetson_direct_actuator_control":
                    False,

                "browser_direct_actuator_control":
                    False,
            },


            "warning": (
                "Heartbeat state is simulation-only. "
                "Physical NanoPC/Jetson Ethernet and ROS 2 "
                "DDS connectivity remain unvalidated."
            ),
        }


distributed_health = (
    DistributedHealthManager()
)
