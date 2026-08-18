#!/usr/bin/env python3

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import (
    LaunchConfiguration,
    PathJoinSubstitution,
)
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    use_sim_time = LaunchConfiguration(
        "use_sim_time"
    )

    safety_profile = LaunchConfiguration(
        "safety_profile"
    )

    estop_state_topic = LaunchConfiguration(
        "estop_state_topic"
    )

    power_monitor_config = PathJoinSubstitution(
        [
            FindPackageShare(
                "humanoid_power_monitor"
            ),
            "config",
            "power_monitor.yaml",
        ]
    )

    power_monitor_node = Node(
        package="humanoid_power_monitor",
        executable="power_monitor_node",
        name="power_monitor_node",
        output="screen",
        parameters=[
            power_monitor_config,
            {
                "use_sim_time":
                    use_sim_time,
            },
        ],
    )

    thermal_safety_node = Node(
        package="humanoid_safety",
        executable="thermal_safety_node",
        name="thermal_safety_node",
        output="screen",
        parameters=[
            {
                "use_sim_time":
                    use_sim_time,
                "safety_profile":
                    safety_profile,
            },
        ],
    )

    estop_supervisor_node = Node(
        package="humanoid_safety",
        executable="estop_supervisor_node",
        name="estop_supervisor_node",
        output="screen",
        parameters=[
            {
                "use_sim_time":
                    use_sim_time,

                "estop_state_topic":
                    estop_state_topic,

                "estop_status_topic":
                    "/humanoid/safety/estop_status",

                "safety_profile":
                    safety_profile,
            },
        ],
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="false",
                description=(
                    "Use ROS simulation time."
                ),
            ),

            DeclareLaunchArgument(
                "safety_profile",
                default_value="production",
                description=(
                    "Safety qualification profile: "
                    "production or simulation."
                ),
            ),

            DeclareLaunchArgument(
                "estop_state_topic",
                default_value=(
                    "/humanoid/hardware/"
                    "estop_state"
                ),
                description=(
                    "Normalized E-stop input. "
                    "Use /test/estop/state "
                    "for MuJoCo simulation."
                ),
            ),

            power_monitor_node,
            thermal_safety_node,
            estop_supervisor_node,
        ]
    )
