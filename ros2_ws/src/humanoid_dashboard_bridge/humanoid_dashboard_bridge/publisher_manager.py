"""Safe ROS publisher framework.

Dashboard 02-45.

All publishers remain WSL2-development publishers.

No actuator command is produced.
"""

from __future__ import annotations

import json
import time

from std_msgs.msg import String


class DashboardPublisherManager:

    STATUS_TOPIC=(
        "/dashboard_bridge/status"
    )

    COMMAND_INTENT_TOPIC=(
        "/dashboard_bridge/virtual/command_intent"
    )


    def __init__(
        self,
        node,
    ):

        self._node=node

        self._sequence=0

        self._command_sequence=0


        self._status_publisher=(
            node.create_publisher(
                String,
                self.STATUS_TOPIC,
                10,
            )
        )


        # This topic is an intent-level development contract.
        # It is NOT connected to an actuator/controller.
        self._command_intent_publisher=(
            node.create_publisher(
                String,
                self.COMMAND_INTENT_TOPIC,
                10,
            )
        )


        self._timer=(
            node.create_timer(
                1.0,
                self._publish_status,
            )
        )


        node.get_logger().info(
            "Virtual ROS publisher framework enabled"
        )

        node.get_logger().info(
            "status_publisher="
            + self.STATUS_TOPIC
        )

        node.get_logger().info(
            "command_intent_publisher="
            + self.COMMAND_INTENT_TOPIC
        )

        node.get_logger().info(
            "command intent publisher is SILENT "
            "until explicitly invoked by later software"
        )


    def _publish_status(
        self,
    ):

        self._sequence += 1


        message=String()

        message.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.bridge-status.v1",

                "source":
                    "WSL2_DASHBOARD_BRIDGE",

                "sequence":
                    self._sequence,

                "timestamp_unix":
                    time.time(),

                "deployment_mode":
                    "development_wsl2",

                "physical_output":
                    False,

                "physical_transport":
                    False,

                "target_control_computer":
                    "NANOPC_T6",

                "target_perception_computer":
                    "JETSON_ORIN_NX",

                "command_intent_transport":
                    "VIRTUAL_ONLY",
            },
            separators=(
                ",",
                ":",
            ),
        )


        self._status_publisher.publish(
            message
        )


    def publish_virtual_intent(
        self,
        intent,
        payload=None,
    ):

        allowed={
            "NOOP_TEST",
            "SOFTWARE_STOP_REQUEST",
            "ZERO_VELOCITY_TEST",
        }


        if intent not in allowed:

            raise ValueError(
                "unsupported WSL2 virtual command intent"
            )


        self._command_sequence += 1


        message=String()

        message.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.virtual-command-intent.v1",

                "source":
                    "WSL2_DASHBOARD_BRIDGE",

                "sequence":
                    self._command_sequence,

                "intent":
                    intent,

                "payload":
                    payload or {},

                "simulation_only":
                    True,

                "physical_output":
                    False,

                "direct_actuator_command":
                    False,
            },
            separators=(
                ",",
                ":",
            ),
        )


        self._command_intent_publisher.publish(
            message
        )
