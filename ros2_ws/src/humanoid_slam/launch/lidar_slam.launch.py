#!/usr/bin/env python3

"""Launch SLAM Toolbox for the humanoid Gazebo LiDAR interface."""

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
    PathJoinSubstitution,
)

from launch_ros.substitutions import FindPackageShare

def generate_launch_description():
    """Create the humanoid LiDAR SLAM launch description."""

    # ============================================================
    # Launch configurations
    # ============================================================

    use_sim_time = LaunchConfiguration("use_sim_time")
    autostart = LaunchConfiguration("autostart")
    slam_params_file = LaunchConfiguration("slam_params_file")

    # ============================================================
    # Default project configuration
    # ============================================================

    default_slam_params_file = PathJoinSubstitution(
        [
            FindPackageShare("humanoid_slam"),
            "config",
            "slam_toolbox_online_async.yaml",
        ]
    )

    slam_toolbox_launch_file = PathJoinSubstitution(
        [
            FindPackageShare("slam_toolbox"),
            "launch",
            "online_async_launch.py",
        ]
    )

    # ============================================================
    # Launch arguments
    # ============================================================

    declare_use_sim_time = DeclareLaunchArgument(
        "use_sim_time",
        default_value="true",
        description="Use Gazebo simulation time from /clock",
    )

    declare_autostart = DeclareLaunchArgument(
        "autostart",
        default_value="true",
        description=(
            "Automatically configure and activate "
            "the SLAM Toolbox lifecycle node"
        ),
    )

    declare_slam_params_file = DeclareLaunchArgument(
        "slam_params_file",
        default_value=default_slam_params_file,
        description=(
            "Absolute path to the humanoid SLAM Toolbox "
            "parameter file"
        ),
    )

    # ============================================================
    # Include the official asynchronous SLAM Toolbox launch
    # ============================================================

    slam_toolbox = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            slam_toolbox_launch_file
        ),
        launch_arguments={
            "use_sim_time": use_sim_time,
            "autostart": autostart,
            "slam_params_file": slam_params_file,
        }.items(),
    )

    return LaunchDescription(
        [
            declare_use_sim_time,
            declare_autostart,
            declare_slam_params_file,
            slam_toolbox,
        ]
    )
