#!/usr/bin/env python3

"""Launch the custom Gazebo robot and SLAM Toolbox together."""

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    TimerAction,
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
    """Create the complete Gazebo plus 2D LiDAR SLAM system."""
    # ============================================================
    # Launch configurations
    # ============================================================

    use_sim_time = LaunchConfiguration("use_sim_time")
    gui = LaunchConfiguration("gui")
    autostart = LaunchConfiguration("autostart")
    slam_params_file = LaunchConfiguration("slam_params_file")

    # ============================================================
    # Default configuration paths
    # ============================================================

    default_slam_params_file = PathJoinSubstitution(
        [
            FindPackageShare("humanoid_slam"),
            "config",
            "slam_toolbox_online_async.yaml",
        ]
    )

    gazebo_launch_file = PathJoinSubstitution(
        [
            FindPackageShare("humanoid_gazebo"),
            "launch",
            "humanoid_mobile_base_world.launch.py",
        ]
    )

    lidar_slam_launch_file = PathJoinSubstitution(
        [
            FindPackageShare("humanoid_slam"),
            "launch",
            "lidar_slam.launch.py",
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
        description="Automatically configure and activate SLAM Toolbox",
    )

    declare_slam_params_file = DeclareLaunchArgument(
        "slam_params_file",
        default_value=default_slam_params_file,
        description="SLAM Toolbox parameter-file path",
    )

    # ============================================================
    # Custom Gazebo world and mobile robot
    # ============================================================

    gazebo_system = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            gazebo_launch_file
        ),
        launch_arguments={
            "use_sim_time": use_sim_time,
            "gui": gui,
        }.items(),
    )

    # ============================================================
    # Project LiDAR SLAM launch
    # ============================================================

    lidar_slam_system = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            lidar_slam_launch_file
        ),
        launch_arguments={
            "use_sim_time": use_sim_time,
            "autostart": autostart,
            "slam_params_file": slam_params_file,
        }.items(),
    )

    # Start SLAM after Gazebo initialization begins.
    #
    # SLAM Toolbox can wait for /clock, LaserScan and TF, so it is
    # safe if a slow Gazebo startup takes longer than this delay.
    delayed_lidar_slam = TimerAction(
        period=15.0,
        actions=[
            lidar_slam_system,
        ],
    )

    return LaunchDescription(
        [
            declare_use_sim_time,
            DeclareLaunchArgument(
                "gui", default_value="true", description="Start the Gazebo client",
            ),
            declare_autostart,
            declare_slam_params_file,
            gazebo_system,
            delayed_lidar_slam,
        ]
    )
