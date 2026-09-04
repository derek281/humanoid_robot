"""ROS diagnostics bridge.

Dashboard 02-48.

Consumes WSL2 virtual DiagnosticArray messages and publishes
a read-only JSON summary.

No physical safety authority is inferred from diagnostics.
"""

from __future__ import annotations

import json
import time

from diagnostic_msgs.msg import (
    DiagnosticArray,
)

from std_msgs.msg import String


class DashboardDiagnosticsBridge:

    SUMMARY_TOPIC=(
        "/dashboard_bridge/diagnostics/summary"
    )


    LEVEL_TEXT={
        0:"OK",
        1:"WARN",
        2:"ERROR",
        3:"STALE",
    }


    def __init__(
        self,
        node,
    ):

        self._node=node


        self._topic=str(
            node.get_parameter(
                "diagnostics_topic"
            ).value
        )


        self._sequence=0
        self._first_received=False


        self._publisher=(
            node.create_publisher(
                String,
                self.SUMMARY_TOPIC,
                10,
            )
        )


        self._subscription=(
            node.create_subscription(
                DiagnosticArray,
                self._topic,
                self._callback,
                10,
            )
        )


        node.get_logger().info(
            "ROS diagnostics bridge enabled"
        )

        node.get_logger().info(
            "diagnostics_subscription="
            + self._topic
        )

        node.get_logger().info(
            "diagnostics_summary="
            + self.SUMMARY_TOPIC
        )


    @staticmethod
    def _level_value(
        value,
    ):
        """Normalize ROS diagnostic uint8 representation.

        Depending on generated ROS/Python bindings, a uint8 can
        appear as an integer or a one-byte bytes-like object.
        """

        if isinstance(
            value,
            (
                bytes,
                bytearray,
                memoryview,
            ),
        ):

            raw=bytes(
                value
            )

            if len(raw)==0:
                return 3

            return int(
                raw[0]
            )


        try:

            return int(
                value
            )


        except (
            TypeError,
            ValueError,
        ):

            # Fail toward STALE instead of crashing the bridge.
            return 3


    def _callback(
        self,
        message,
    ):

        self._sequence += 1


        entries=[]
        levels=[]


        for status in message.status:

            level=(
                self._level_value(
                    status.level
                )
            )


            levels.append(
                level
            )


            values={

                item.key:
                    item.value

                for item
                in status.values
            }


            entries.append(
                {
                    "name":
                        status.name,

                    "level":
                        self.LEVEL_TEXT.get(
                            level,
                            "UNKNOWN",
                        ),

                    "level_value":
                        level,

                    "message":
                        status.message,

                    "hardware_id":
                        status.hardware_id,

                    "values":
                        values,
                }
            )


        max_level=max(
            levels,
            default=0,
        )


        summary=String()


        summary.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.diagnostics-summary.v1",

                "source_topic":
                    self._topic,

                "sequence":
                    self._sequence,

                "timestamp_unix":
                    time.time(),

                "overall_level":
                    self.LEVEL_TEXT.get(
                        max_level,
                        "UNKNOWN",
                    ),

                "overall_level_value":
                    max_level,

                "status_count":
                    len(
                        entries
                    ),

                "statuses":
                    entries,

                "development_environment":
                    "WSL2",

                "simulation_only":
                    True,

                "physical_output":
                    False,

                "physical_safety_validated":
                    False,
            },
            separators=(
                ",",
                ":",
            ),
        )


        self._publisher.publish(
            summary
        )


        if not self._first_received:

            self._first_received=True

            self._node.get_logger().info(
                "first virtual diagnostics array received"
            )
