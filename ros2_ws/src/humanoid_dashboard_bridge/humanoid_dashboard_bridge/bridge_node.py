"""Humanoid dashboard ROS 2 bridge.

Current environment:
    Windows Dev PC + WSL2 + ROS 2 Humble.

NanoPC T6 and Jetson Orin NX remain future deployment targets.

Dashboard 02 safety rule:
    physical_output = false
    enable_physical_transport = false
"""

from __future__ import annotations

import platform

import rclpy

from rclpy.node import Node


# DASHBOARD_BRIDGE_EXTENSION_IMPORTS

from .topic_subscription_manager import (
    DashboardTopicSubscriptionManager,
)

from .publisher_manager import (
    DashboardPublisherManager,
)

from .service_client_manager import (
    DashboardServiceClientManager,
)

from .action_client_manager import (
    DashboardActionClientManager,
)

from .diagnostics_bridge import (
    DashboardDiagnosticsBridge,
)

from .joint_state_bridge import (
    DashboardJointStateBridge,
)

# END_DASHBOARD_BRIDGE_EXTENSION_IMPORTS


class DashboardBridgeNode(Node):

    def __init__(
        self,
    ):

        super().__init__(
            "humanoid_dashboard_bridge"
        )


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


        self.declare_parameter(
            "physical_output",
            False,
        )

        self.declare_parameter(
            "enable_physical_transport",
            False,
        )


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


        self.declare_parameter(
            "enable_diagnostics_bridge",
            False,
        )

        self.declare_parameter(
            "diagnostics_topic",
            "/dashboard_bridge/virtual/diagnostics",
        )


        self.declare_parameter(
            "enable_joint_state_subscription",
            False,
        )

        self.declare_parameter(
            "joint_state_topic",
            "/joint_states",
        )


        physical_output=bool(
            self.get_parameter(
                "physical_output"
            ).value
        )

        physical_transport=bool(
            self.get_parameter(
                "enable_physical_transport"
            ).value
        )


        if physical_output:

            raise RuntimeError(
                "Dashboard 02 bridge forbids "
                "physical_output=true"
            )


        if physical_transport:

            raise RuntimeError(
                "Dashboard 02 bridge forbids "
                "enable_physical_transport=true"
            )


        self._subscription_manager=None
        self._publisher_manager=None
        self._service_client_manager=None
        self._action_client_manager=None
        self._diagnostics_bridge=None
        self._joint_state_bridge=None


        # DASHBOARD_BRIDGE_EXTENSION_SETUP

        if bool(
            self.get_parameter(
                "enable_topic_subscriptions"
            ).value
        ):

            self._subscription_manager=(
                DashboardTopicSubscriptionManager(
                    self
                )
            )


        if bool(
            self.get_parameter(
                "enable_command_publishers"
            ).value
        ):

            self._publisher_manager=(
                DashboardPublisherManager(
                    self
                )
            )


        if bool(
            self.get_parameter(
                "enable_service_clients"
            ).value
        ):

            self._service_client_manager=(
                DashboardServiceClientManager(
                    self
                )
            )


        if bool(
            self.get_parameter(
                "enable_action_clients"
            ).value
        ):

            self._action_client_manager=(
                DashboardActionClientManager(
                    self
                )
            )


        if bool(
            self.get_parameter(
                "enable_diagnostics_bridge"
            ).value
        ):

            self._diagnostics_bridge=(
                DashboardDiagnosticsBridge(
                    self
                )
            )


        if bool(
            self.get_parameter(
                "enable_joint_state_subscription"
            ).value
        ):

            self._joint_state_bridge=(
                DashboardJointStateBridge(
                    self
                )
            )

        # END_DASHBOARD_BRIDGE_EXTENSION_SETUP


        self.get_logger().info(
            "Humanoid dashboard ROS 2 bridge started"
        )

        self.get_logger().info(
            "deployment_mode="
            + str(
                self.get_parameter(
                    "deployment_mode"
                ).value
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
