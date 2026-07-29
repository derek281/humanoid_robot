#!/usr/bin/env python3

"""Launch Section 05-06.19 with dynamic fixed-foot balance references."""

from pathlib import Path

from ament_index_python.packages import (
    get_package_share_directory,
)
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
)
from launch.launch_description_sources import (
    PythonLaunchDescriptionSource,
)
from launch.substitutions import (
    LaunchConfiguration,
)
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    """Create the complete Section 05-06.19 repaired runtime."""

    use_sim_time = LaunchConfiguration(
        "use_sim_time"
    )

    package_share = Path(
        get_package_share_directory(
            "humanoid_control"
        )
    )

    existing_section_launch = (
        package_share
        / "launch"
        / (
            "section_05_06_19_"
            "first_controlled_standing.launch.py"
        )
    )

    balance_configuration = (
        package_share
        / "config"
        / (
            "fixed_foot_balance_"
            "reference_controller.yaml"
        )
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="true",
                description=(
                    "Use the MuJoCo ROS simulation clock."
                ),
            ),

            # Existing MuJoCo, estimator, standing-reference,
            # posture-hold, and safety-gate runtime.
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    str(
                        existing_section_launch
                    )
                ),
                launch_arguments={
                    "use_sim_time": use_sim_time,
                }.items(),
            ),

            # New high-level controller. It publishes joint
            # references only and is disabled at startup.
            Node(
                package="humanoid_control",
                executable=(
                    "fixed_foot_balance_"
                    "reference_controller"
                ),
                name=(
                    "fixed_foot_balance_"
                    "reference_controller"
                ),
                output="screen",
                parameters=[
                    str(
                        balance_configuration
                    ),
                    {
                        "use_sim_time": use_sim_time,
                    },
                ],
            ),
        ]
    )
