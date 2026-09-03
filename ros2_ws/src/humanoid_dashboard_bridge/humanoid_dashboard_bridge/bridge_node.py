"""ROS 2 dashboard bridge foundation.

Dashboard 02-43.

Current execution environment:
    Windows Dev PC + WSL2 + ROS 2 Humble.

The real NanoPC T6 and Jetson Orin NX are future deployment
targets only.

No robot topics, services, actions, or actuator commands are
implemented in this section.
"""

from __future__ import annotations

import platform

import rclpy

from rclpy.node import Node


class DashboardBridgeNode(Node):

    def __init__(self):

        super().__init__(
            "humanoid_dashboard_bridge"
        )


        # --------------------------------------------------
        # Development / deployment identity
        # --------------------------------------------------

        self.declare_parameter(
            "deployment_mode",
            "development_wsl2",
        )

        self.declare_parameter(
            "target_control_computer",
            "NANOPC_T6",
        )

        self.declare_parameter(
            "target_perception_computer",
            "JETSON_ORIN_NX",
        )


        # --------------------------------------------------
        # Safety boundaries for Dashboard 02
        # --------------------------------------------------

        self.declare_parameter(
            "physical_output",
            False,
        )

        self.declare_parameter(
            "enable_physical_transport",
            False,
        )


        # --------------------------------------------------
        # Features intentionally disabled until later
        # Dashboard 02 sections.
        # --------------------------------------------------

        self.declare_parameter(
            "enable_topic_subscriptions",
            False,
        )

        self.declare_parameter(
            "enable_command_publishers",
            False,
        )

        self.declare_parameter(
            "enable_service_clients",
            False,
        )

        self.declare_parameter(
            "enable_action_clients",
            False,
        )


        deployment_mode=(
            self.get_parameter(
                "deployment_mode"
            )
            .value
        )


        physical_output=bool(
            self.get_parameter(
                "physical_output"
            )
            .value
        )


        physical_transport=bool(
            self.get_parameter(
                "enable_physical_transport"
            )
            .value
        )


        # --------------------------------------------------
        # Dashboard 02 fail-closed boundary.
        #
        # No physical-output mode is permitted while this
        # bridge is being developed/validated on WSL2.
        # --------------------------------------------------

        if physical_output:

            raise RuntimeError(
                "Dashboard 02-43 forbids "
                "physical_output=true"
            )


        if physical_transport:

            raise RuntimeError(
                "Dashboard 02-43 forbids "
                "enable_physical_transport=true"
            )


        self.get_logger().info(
            "Humanoid dashboard ROS 2 bridge started"
        )

        self.get_logger().info(
            "deployment_mode="
            + str(
                deployment_mode
            )
        )

        self.get_logger().info(
            "development_host="
            + platform.node()
        )

        self.get_logger().info(
            "target_control_computer="
            + str(
                self.get_parameter(
                    "target_control_computer"
                ).value
            )
        )

        self.get_logger().info(
            "target_perception_computer="
            + str(
                self.get_parameter(
                    "target_perception_computer"
                ).value
            )
        )

        self.get_logger().info(
            "physical_output=false"
        )

        self.get_logger().info(
            "physical_transport=false"
        )

        self.get_logger().info(
            "02-43 foundation only: "
            "application ROS I/O is not enabled"
        )


def main(
    args=None,
):

    rclpy.init(
        args=args
    )


    node=None


    try:

        node=DashboardBridgeNode()

        rclpy.spin(
            node
        )


    except KeyboardInterrupt:

        pass


    finally:

        if node is not None:

            node.destroy_node()


        if rclpy.ok():

            rclpy.shutdown()


if __name__=="__main__":

    main()
