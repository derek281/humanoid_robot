"""Virtual ros2_control state fixture.

Dashboard 02-50.

This is a WSL2 software model of the future ros2_control
deployment contract.

It is NOT a real controller_manager or hardware_interface.
"""

from __future__ import annotations

import json
import time

import rclpy
from rclpy.executors import ExternalShutdownException


def _safe_rclpy_spin(*args, **kwargs):
    """
    Spin until normal ROS shutdown.

    Ctrl+C may invalidate the rclpy context before spin()
    returns.  That is a normal shutdown condition and must
    not be printed as a traceback.
    """
    try:
        return rclpy.spin(
            *args,
            **kwargs,
        )

    except (
        KeyboardInterrupt,
        ExternalShutdownException,
    ):
        return None


from rclpy.node import Node

from std_msgs.msg import String

from .joint_contract import (
    CANONICAL_JOINTS,
    JOINT_COUNT,
)


class VirtualRos2ControlStateFixture(Node):

    TOPIC=(
        "/dashboard_bridge/virtual/ros2_control/state"
    )


    def __init__(self):

        super().__init__(
            "dashboard_virtual_ros2_control_state_fixture"
        )


        self.declare_parameter(
            "physical_output",
            False,
        )


        if bool(
            self.get_parameter(
                "physical_output"
            ).value
        ):

            raise RuntimeError(
                "Virtual ros2_control state fixture "
                "forbids physical_output=true"
            )


        self._sequence=0


        self._publisher=(
            self.create_publisher(
                String,
                self.TOPIC,
                10,
            )
        )


        self._timer=(
            self.create_timer(
                0.1,
                self._publish,
            )
        )


        self.get_logger().info(
            "WSL2 virtual ros2_control state fixture started"
        )

        self.get_logger().info(
            "state_topic="
            + self.TOPIC
        )

        self.get_logger().info(
            "physical_output=false"
        )


    def _publish(self):

        self._sequence += 1


        msg=String()


        msg.data=json.dumps(
            {
                "schema_version":
                    "humanoid.dashboard.virtual-ros2-control-state.v1",

                "sequence":
                    self._sequence,

                "timestamp_unix":
                    time.time(),

                "environment":
                    "WSL2",

                "controller_manager":
                    "VIRTUAL",

                "hardware_state":
                    "VIRTUAL_READY",

                "controllers":[
                    {
                        "name":
                            "joint_state_broadcaster",

                        "state":
                            "ACTIVE",

                        "type":
                            "joint_state_broadcaster",
                    },

                    {
                        "name":
                            "virtual_joint_group_controller",

                        "state":
                            "INACTIVE",

                        "type":
                            "VIRTUAL_POSITION_CONTROLLER",
                    },
                ],

                "joint_names":
                    list(
                        CANONICAL_JOINTS
                    ),

                "joint_count":
                    JOINT_COUNT,

                "state_interfaces":[
                    "position",
                    "velocity",
                    "effort",
                ],

                "command_interface_available":
                    False,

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
            msg
        )


def main(args=None):

    rclpy.init(args=args)

    node=None

    try:

        node=(
            VirtualRos2ControlStateFixture()
        )

        _safe_rclpy_spin(node)

    except KeyboardInterrupt:

        pass

    finally:

        if node is not None:
            node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__=="__main__":
    main()
