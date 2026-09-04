"""Virtual ros2_control command interface.

Dashboard 02-51.

This class owns the virtual joint command publisher.

Commands can only be emitted when the caller explicitly proves
that the Dashboard 02-52 software safety gate has admitted them.
"""

from __future__ import annotations

import json
import math
import time

from std_msgs.msg import String

from .joint_contract import (
    CANONICAL_JOINTS,
    JOINT_COUNT,
)


class DashboardRos2ControlCommandInterface:

    COMMAND_TOPIC=(
        "/dashboard_bridge/virtual/ros2_control/joint_command"
    )


    POSITION_LIMIT=3.2


    def __init__(
        self,
        node,
    ):

        self._node=node

        self._sequence=0


        self._publisher=(
            node.create_publisher(
                String,
                self.COMMAND_TOPIC,
                10,
            )
        )


        node.get_logger().info(
            "Virtual ros2_control command interface enabled"
        )

        node.get_logger().info(
            "ros2_control_command_topic="
            + self.COMMAND_TOPIC
        )

        node.get_logger().info(
            "command publisher locked behind software safety gate"
        )


    def publish_joint_positions(
        self,
        *,
        joint_names,
        positions,
        source,
        safety_gate_passed,
    ):

        if safety_gate_passed is not True:

            raise PermissionError(
                "virtual ros2_control command rejected: "
                "safety_gate_passed is not true"
            )


        if list(
            joint_names
        ) != list(
            CANONICAL_JOINTS
        ):

            raise ValueError(
                "canonical 20-joint ordering required"
            )


        if len(
            positions
        ) != JOINT_COUNT:

            raise ValueError(
                "exactly 20 positions required"
            )


        normalized=[]


        for value in positions:

            value=float(
                value
            )


            if not math.isfinite(
                value
            ):

                raise ValueError(
                    "non-finite joint position"
                )


            if abs(
                value
            ) > self.POSITION_LIMIT:

                raise ValueError(
                    "virtual position exceeds "
                    f"+/-{self.POSITION_LIMIT}"
                )


            normalized.append(
                value
            )


        self._sequence += 1


        msg=String()


        msg.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.virtual-ros2-control-command.v1",

                "sequence":
                    self._sequence,

                "timestamp_unix":
                    time.time(),

                "source":
                    str(
                        source
                    ),

                "joint_names":
                    list(
                        CANONICAL_JOINTS
                    ),

                "positions":
                    normalized,

                "mode":
                    "POSITION",

                "safety_gate_passed":
                    True,

                "simulation_only":
                    True,

                "physical_output":
                    False,

                "physical_transport":
                    False,

                "direct_hardware_command":
                    False,
            },
            separators=(",", ":"),
        )


        self._publisher.publish(
            msg
        )


        return self._sequence
