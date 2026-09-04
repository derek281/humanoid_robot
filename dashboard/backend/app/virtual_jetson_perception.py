"""Virtual Jetson Orin NX perception telemetry.

Dashboard 02-40.

Runs entirely on the WSL2 development PC.

This module represents the future Jetson perception contract.
Real Jetson, Ethernet and ROS 2 DDS integration remain pending.
"""

from __future__ import annotations

import time

from copy import deepcopy
from datetime import datetime, timezone
from threading import RLock


class VirtualJetsonPerception:

    SCHEMA_VERSION = (
        "humanoid.virtual-jetson-perception.v1"
    )

    SUBSYSTEMS = (
        "realsense",
        "lidar",
        "slam",
        "vision",
        "perception_fusion",
    )

    REQUIRED_FOR_AUTONOMY = (
        "realsense",
        "lidar",
        "slam",
        "perception_fusion",
    )


    DEFAULT_PAYLOADS = {

        "realsense": {
            "device":
                "Intel RealSense D435i",

            "rgb_available":
                True,

            "depth_available":
                True,

            "imu_available":
                True,

            "rgb_fps":
                30.0,

            "depth_fps":
                30.0,
        },


        "lidar": {
            "device":
                "SLAMTEC LPX-T1",

            "scan_available":
                True,

            "scan_hz":
                10.0,

            "range_max_m":
                40.0,
        },


        "slam": {
            "tracking_state":
                "TRACKING",

            "map_available":
                True,

            "localization_available":
                True,
        },


        "vision": {
            "inference_available":
                True,

            "inference_fps":
                15.0,

            "object_detection":
                True,

            "virtual_detection_count":
                3,
        },


        "perception_fusion": {
            "fusion_state":
                "FUSED",

            "pose_estimate_available":
                True,

            "obstacle_model_available":
                True,
        },
    }


    def __init__(
        self,
        *,
        timeout_sec: float = 1.5,
    ):

        self._lock=RLock()

        self._timeout_sec=(
            float(timeout_sec)
        )

        self._records={}

        self.reset()


    @staticmethod
    def _now():

        return datetime.now(
            timezone.utc
        ).isoformat()


    def reset(self):

        with self._lock:

            self._records={

                name: {
                    "sequence":
                        0,

                    "last_update":
                        None,

                    "last_monotonic":
                        None,

                    "payload":
                        None,
                }

                for name
                in self.SUBSYSTEMS
            }


            return {
                "accepted":
                    True,

                "simulation_only":
                    True,

                "physical_output":
                    False,
            }


    def update(
        self,
        subsystem: str,
        payload: dict | None = None,
    ):

        name=(
            subsystem
            .strip()
            .lower()
        )


        if name not in self.SUBSYSTEMS:

            return {
                "accepted":
                    False,

                "reason":(
                    "unknown virtual Jetson "
                    f"subsystem: {name}"
                ),

                "valid_subsystems":
                    list(
                        self.SUBSYSTEMS
                    ),

                "simulation_only":
                    True,

                "physical_output":
                    False,
            }


        with self._lock:

            record=(
                self._records[
                    name
                ]
            )


            record[
                "sequence"
            ] += 1

            record[
                "last_update"
            ]=self._now()

            record[
                "last_monotonic"
            ]=time.monotonic()

            record[
                "payload"
            ]=deepcopy(
                payload
                if payload is not None
                else self.DEFAULT_PAYLOADS[
                    name
                ]
            )


            return {
                "accepted":
                    True,

                "subsystem":
                    name,

                "sequence":
                    record[
                        "sequence"
                    ],

                "timestamp":
                    record[
                        "last_update"
                    ],

                "payload":
                    deepcopy(
                        record[
                            "payload"
                        ]
                    ),

                "source":
                    "WSL2_VIRTUAL_JETSON_FIXTURE",

                "simulation_only":
                    True,

                "physical_output":
                    False,
            }


    def status(self):

        with self._lock:

            now=time.monotonic()

            subsystems={}


            for name in self.SUBSYSTEMS:

                record=(
                    self._records[
                        name
                    ]
                )


                last_monotonic=(
                    record[
                        "last_monotonic"
                    ]
                )


                if last_monotonic is None:

                    age=None
                    fresh=False
                    state="NO_DATA"


                else:

                    age=(
                        now
                        -
                        last_monotonic
                    )

                    fresh=(
                        age
                        <=
                        self._timeout_sec
                    )

                    state=(
                        "FRESH"
                        if fresh
                        else "STALE"
                    )


                subsystems[
                    name
                ]={

                    "state":
                        state,

                    "fresh":
                        fresh,

                    "age_sec":
                        age,

                    "timeout_sec":
                        self._timeout_sec,

                    "sequence":
                        record[
                            "sequence"
                        ],

                    "last_update":
                        record[
                            "last_update"
                        ],

                    "payload":
                        deepcopy(
                            record[
                                "payload"
                            ]
                        ),

                    "virtual":
                        True,
                }


            required_fresh=all(

                subsystems[
                    name
                ][
                    "fresh"
                ]

                for name
                in self.REQUIRED_FOR_AUTONOMY
            )


            any_received=any(

                subsystems[
                    name
                ][
                    "sequence"
                ] > 0

                for name
                in self.SUBSYSTEMS
            )


            if required_fresh:

                overall_state=(
                    "READY"
                )

            elif any_received:

                overall_state=(
                    "INCOMPLETE_OR_STALE"
                )

            else:

                overall_state=(
                    "NO_DATA"
                )


            return {
                "schema_version":
                    self.SCHEMA_VERSION,

                "mode":
                    "simulation",

                "source":
                    "WSL2_VIRTUAL_JETSON_FIXTURE",

                "target_computer":
                    "JETSON_ORIN_NX",

                "overall_state":
                    overall_state,

                "required_for_autonomy":
                    list(
                        self.REQUIRED_FOR_AUTONOMY
                    ),

                "required_for_autonomy_fresh":
                    required_fresh,

                "subsystems":
                    subsystems,

                "physical_jetson_present":
                    False,

                "ethernet_validated":
                    False,

                "ros2_dds_validated":
                    False,

                "physical_output":
                    False,

                "warning":(
                    "virtual perception telemetry only; "
                    "real Jetson Orin NX is not connected"
                ),
            }


virtual_jetson_perception=(
    VirtualJetsonPerception()
)
