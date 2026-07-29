#!/usr/bin/env python3

"""
Launch the Section 05-06.19 first controlled-standing runtime.

This launch contains:

- MuJoCo floating-base ros2_control runtime;
- joint and pelvis-IMU broadcasters;
- the F/T-independent standing-state pipeline;
- the nominal posture-hold controller.

Safety behavior:

- nominal_posture_hold_controller starts disabled;
- safe_effort_controller remains inactive until explicitly activated;
- standing_command_gate starts and remains disarmed;
- no F/T topic enters the mandatory control path.
"""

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
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    """Create the Section 05-06.19 launch description."""

    use_sim_time = LaunchConfiguration(
        "use_sim_time"
    )

    humanoid_control_share = (
        get_package_share_directory(
            "humanoid_control"
        )
    )

    base_launch_path = (
        humanoid_control_share
        + "/launch/"
        + "section_05_06_16c_single_terminal.launch.py"
    )

    posture_configuration_path = (
        humanoid_control_share
        + "/config/"
        + "nominal_posture_hold_controller.yaml"
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="true",
                description=(
                    "Use the MuJoCo simulation clock."
                ),
            ),

            # Complete state-estimation and safety-gate runtime.
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    base_launch_path
                ),
                launch_arguments={
                    "use_sim_time": use_sim_time,
                }.items(),
            ),

            # Low-level joint-space posture controller.
            # It starts disabled and publishes exact zero effort.
            Node(
                package="humanoid_control",
                executable=(
                    "nominal_posture_hold_controller"
                ),
                name=(
                    "nominal_posture_hold_controller"
                ),
                output="screen",
                parameters=[
                    posture_configuration_path,
                    {
                        "use_sim_time": use_sim_time,
                        "enable_static_feedforward": False,
                    },
                ],
            ),
        ]
    )
