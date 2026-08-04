#!/usr/bin/env python3
"""Launch the compact ASIMOV Layer 03-03 state-estimation pipeline."""

from pathlib import Path

from ament_index_python.packages import (
    get_package_share_directory,
)
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    """Create the compact profiled state pipeline."""

    package_share = Path(
        get_package_share_directory(
            "humanoid_state_estimation"
        )
    )

    estimator_config = str(
        package_share
        / "config"
        / "floating_base_estimator.yaml"
    )

    root_config = str(
        package_share
        / "config"
        / "root_state_publishers.yaml"
    )

    supervision_config = str(
        package_share
        / "config"
        / "pipeline_supervision.yaml"
    )

    input_profile = LaunchConfiguration(
        "input_profile"
    )

    use_sim_time = LaunchConfiguration(
        "use_sim_time"
    )

    source_timeout_sec = LaunchConfiguration(
        "source_timeout_sec"
    )

    output_timeout_sec = LaunchConfiguration(
        "output_timeout_sec"
    )

    startup_grace_sec = LaunchConfiguration(
        "startup_grace_sec"
    )

    recovery_check_count = LaunchConfiguration(
        "recovery_check_count"
    )

    common_time_parameter = {
        "use_sim_time": ParameterValue(
            use_sim_time,
            value_type=bool,
        ),
    }

    router = Node(
        package="humanoid_state_estimation",
        executable="humanoid_state_input_router",
        name="humanoid_state_input_router",
        output="screen",
        parameters=[
            supervision_config,
            common_time_parameter,
            {
                "input_profile": input_profile,
                "source_timeout_sec": ParameterValue(
                    source_timeout_sec,
                    value_type=float,
                ),
                "startup_grace_sec": ParameterValue(
                    startup_grace_sec,
                    value_type=float,
                ),
            },
        ],
    )

    estimator = Node(
        package="humanoid_state_estimation",
        executable="humanoid_floating_base_estimator",
        name="humanoid_floating_base_estimator",
        output="screen",
        parameters=[
            estimator_config,
            common_time_parameter,
        ],
    )

    odometry = Node(
        package="humanoid_state_estimation",
        executable="humanoid_odometry_publisher",
        name="humanoid_odometry_publisher",
        output="screen",
        parameters=[
            root_config,
            common_time_parameter,
        ],
    )

    odom_tf = Node(
        package="humanoid_state_estimation",
        executable="humanoid_odom_tf_publisher",
        name="humanoid_odom_tf_publisher",
        output="screen",
        parameters=[
            root_config,
            common_time_parameter,
        ],
    )

    pelvis_tf = Node(
        package="humanoid_state_estimation",
        executable="humanoid_pelvis_tf_publisher",
        name="humanoid_pelvis_tf_publisher",
        output="screen",
        parameters=[
            root_config,
            common_time_parameter,
        ],
    )

    watchdog = Node(
        package="humanoid_state_estimation",
        executable="humanoid_pipeline_watchdog",
        name="humanoid_pipeline_watchdog",
        output="screen",
        parameters=[
            supervision_config,
            common_time_parameter,
            {
                "source_timeout_sec": ParameterValue(
                    source_timeout_sec,
                    value_type=float,
                ),
                "output_timeout_sec": ParameterValue(
                    output_timeout_sec,
                    value_type=float,
                ),
                "startup_grace_sec": ParameterValue(
                    startup_grace_sec,
                    value_type=float,
                ),
                "recovery_check_count": ParameterValue(
                    recovery_check_count,
                    value_type=int,
                ),
            },
        ],
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "input_profile",
                default_value="mujoco",
                description=(
                    "Selected fixed input profile: "
                    "mujoco or real."
                ),
            ),
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="true",
                description=(
                    "Use the ROS simulation clock."
                ),
            ),
            DeclareLaunchArgument(
                "source_timeout_sec",
                default_value="0.750",
            ),
            DeclareLaunchArgument(
                "output_timeout_sec",
                default_value="0.750",
            ),
            DeclareLaunchArgument(
                "startup_grace_sec",
                default_value="3.000",
            ),
            DeclareLaunchArgument(
                "recovery_check_count",
                default_value="10",
            ),
            router,
            estimator,
            odometry,
            odom_tf,
            pelvis_tf,
            watchdog,
        ]
    )