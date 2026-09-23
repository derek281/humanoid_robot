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

from .ros2_control_state_bridge import (
    DashboardRos2ControlStateBridge,
)

from .ros2_control_command_interface import (
    DashboardRos2ControlCommandInterface,
)

from .safety_gated_joint_command import (
    DashboardSafetyGatedJointCommand,
)

from .motion_arbitrator import (
    DashboardMotionArbitrator,
)

from .walking_command_backend import (
    DashboardWalkingCommandBackend,
)

from .joystick_backend import (
    DashboardJoystickBackend,
)

from .pose_execution_backend import (
    DashboardPoseExecutionBackend,
)

from .action_execution_backend import (
    DashboardActionExecutionBackend,
)

from .realsense_telemetry_bridge import (
    DashboardRealSenseTelemetryBridge,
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


        self.declare_parameter(
            "enable_ros2_control_state",
            False,
        )

        self.declare_parameter(
            "ros2_control_state_topic",
            "/dashboard_bridge/virtual/ros2_control/state",
        )


        self.declare_parameter(
            "enable_ros2_control_command_interface",
            False,
        )


        self.declare_parameter(
            "enable_safety_gated_joint_commands",
            False,
        )


        self.declare_parameter(
            "enable_motion_arbitration",
            False,
        )


        self.declare_parameter(
            "enable_walking_command_backend",
            False,
        )


        self.declare_parameter(
            "enable_joystick_backend",
            False,
        )


        self.declare_parameter(
            "enable_pose_execution_backend",
            False,
        )


        self.declare_parameter(
            "enable_action_execution_backend",
            False,
        )

        self.declare_parameter(
            "joystick_topic",
            "/dashboard_bridge/virtual/joystick/joy",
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
        self._ros2_control_state_bridge=None
        self._ros2_control_command_interface=None
        self._safety_gated_joint_command=None
        self._motion_arbitrator=None
        self._walking_command_backend=None
        self._joystick_backend=None
        self._pose_execution_backend=None
        self._action_execution_backend=None
        self._realsense_telemetry_bridge=None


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


        if bool(
            self.get_parameter(
                "enable_ros2_control_state"
            ).value
        ):

            self._ros2_control_state_bridge=(
                DashboardRos2ControlStateBridge(
                    self
                )
            )


        if bool(
            self.get_parameter(
                "enable_ros2_control_command_interface"
            ).value
        ):

            self._ros2_control_command_interface=(
                DashboardRos2ControlCommandInterface(
                    self
                )
            )


        if bool(
            self.get_parameter(
                "enable_safety_gated_joint_commands"
            ).value
        ):

            if self._ros2_control_command_interface is None:

                raise RuntimeError(
                    "safety-gated joint commands require "
                    "ros2_control command interface"
                )


            self._safety_gated_joint_command=(
                DashboardSafetyGatedJointCommand(
                    self,
                    self._ros2_control_command_interface,
                )
            )


        if bool(
            self.get_parameter(
                "enable_motion_arbitration"
            ).value
        ):

            self._motion_arbitrator=(
                DashboardMotionArbitrator(
                    self
                )
            )


        if bool(
            self.get_parameter(
                "enable_walking_command_backend"
            ).value
        ):

            if self._motion_arbitrator is None:

                raise RuntimeError(
                    "walking backend requires "
                    "motion arbitration"
                )


            self._walking_command_backend=(
                DashboardWalkingCommandBackend(
                    self,
                    self._motion_arbitrator,
                )
            )


        if bool(
            self.get_parameter(
                "enable_joystick_backend"
            ).value
        ):

            if self._motion_arbitrator is None:

                raise RuntimeError(
                    "joystick backend requires "
                    "motion arbitration"
                )


            self._joystick_backend=(
                DashboardJoystickBackend(
                    self,
                    self._motion_arbitrator,
                )
            )


        if bool(
            self.get_parameter(
                "enable_pose_execution_backend"
            ).value
        ):

            if self._motion_arbitrator is None:

                raise RuntimeError(
                    "pose execution requires "
                    "motion arbitration"
                )


            self._pose_execution_backend=(
                DashboardPoseExecutionBackend(
                    self,
                    self._motion_arbitrator,
                )
            )


        if bool(
            self.get_parameter(
                "enable_action_execution_backend"
            ).value
        ):

            if self._motion_arbitrator is None:

                raise RuntimeError(
                    "action execution requires "
                    "motion arbitration"
                )


            self._action_execution_backend=(
                DashboardActionExecutionBackend(
                    self,
                    self._motion_arbitrator,
                )
            )

        self.declare_parameter(
            "enable_realsense_telemetry_bridge",
            False,
        )

        if bool(
            self.get_parameter(
                "enable_realsense_telemetry_bridge"
            ).value
        ):

            self._realsense_telemetry_bridge=(
                DashboardRealSenseTelemetryBridge(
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

        _safe_rclpy_spin(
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
