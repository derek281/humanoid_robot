"""Read-only virtual ros2_control state bridge.

Dashboard 02-50.
"""

from __future__ import annotations

import json
import time

from std_msgs.msg import String

from .joint_contract import (
    CANONICAL_JOINTS,
    JOINT_COUNT,
)


class DashboardRos2ControlStateBridge:

    SUMMARY_TOPIC=(
        "/dashboard_bridge/ros2_control/state/status"
    )


    def __init__(
        self,
        node,
    ):

        self._node=node


        self._source_topic=str(
            node.get_parameter(
                "ros2_control_state_topic"
            ).value
        )


        self._count=0
        self._parse_errors=0


        self._publisher=(
            node.create_publisher(
                String,
                self.SUMMARY_TOPIC,
                10,
            )
        )


        self._subscription=(
            node.create_subscription(
                String,
                self._source_topic,
                self._callback,
                10,
            )
        )


        node.get_logger().info(
            "Virtual ros2_control state integration enabled"
        )

        node.get_logger().info(
            "ros2_control_state_subscription="
            + self._source_topic
        )


    def _callback(
        self,
        message,
    ):

        self._count += 1


        try:

            data=json.loads(
                message.data
            )

        except Exception:

            self._parse_errors += 1
            return


        names=(
            data.get(
                "joint_names",
                [],
            )
        )


        controllers=(
            data.get(
                "controllers",
                [],
            )
        )


        controller_states={

            item.get("name"):
                item.get("state")

            for item
            in controllers
        }


        valid=(

            names
            ==
            list(
                CANONICAL_JOINTS
            )

            and
            data.get(
                "joint_count"
            )
            ==
            JOINT_COUNT

            and
            controller_states.get(
                "joint_state_broadcaster"
            )
            ==
            "ACTIVE"

            and
            data.get(
                "real_controller_manager"
            )
            is False

            and
            data.get(
                "real_hardware_interface"
            )
            is False

            and
            data.get(
                "physical_output"
            )
            is False
        )


        status=String()


        status.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.ros2-control-state-status.v1",

                "timestamp_unix":
                    time.time(),

                "message_count":
                    self._count,

                "parse_errors":
                    self._parse_errors,

                "valid":
                    valid,

                "joint_count":
                    len(
                        names
                    ),

                "canonical_joint_set_match":
                    names
                    ==
                    list(
                        CANONICAL_JOINTS
                    ),

                "joint_state_broadcaster_state":
                    controller_states.get(
                        "joint_state_broadcaster",
                        "UNKNOWN",
                    ),

                "virtual_controller_state":
                    controller_states.get(
                        "virtual_joint_group_controller",
                        "UNKNOWN",
                    ),

                "real_controller_manager":
                    False,

                "real_hardware_interface":
                    False,

                "simulation_only":
                    True,

                "physical_output":
                    False,

                "physical_transport":
                    False,
            },
            separators=(",", ":"),
        )


        self._publisher.publish(
            status
        )
