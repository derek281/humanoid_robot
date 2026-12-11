#!/usr/bin/env python3

"""Start the Gazebo mobile base and the project RGB-D mapper."""

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument, GroupAction, IncludeLaunchDescription, SetEnvironmentVariable,
)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    """Use the Gazebo camera topics and odometry TF in the shared mapping launch."""
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(PathJoinSubstitution([
            FindPackageShare("humanoid_gazebo"), "launch", "humanoid_mobile_base_world.launch.py",
        ])),
        launch_arguments={
            "use_sim_time": LaunchConfiguration("use_sim_time"),
            "gui": LaunchConfiguration("gui"),
        }.items(),
    )
    rgbd = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(PathJoinSubstitution([
            FindPackageShare("humanoid_slam"), "launch", "rtabmap_rgbd_mapping.launch.py",
        ])),
        launch_arguments={
            "use_sim_time": LaunchConfiguration("use_sim_time"),
            "rviz": LaunchConfiguration("rviz"),
            "rtabmap_viz": LaunchConfiguration("rtabmap_viz"),
            "database_path": LaunchConfiguration("database_path"),
        }.items(),
    )
    return LaunchDescription([
        SetEnvironmentVariable("GAZEBO_MODEL_DATABASE_URI", ""),
        DeclareLaunchArgument("use_sim_time", default_value="true"),
        DeclareLaunchArgument("gui", default_value="true", description="Start the Gazebo client"),
        DeclareLaunchArgument("rviz", default_value="false"),
        DeclareLaunchArgument("rtabmap_viz", default_value="false"),
        DeclareLaunchArgument(
            "database_path",
            default_value="~/.ros/humanoid_gazebo_rgbd_mapping.db",
            description="Persistent Gazebo RTAB-Map database. Use a new path for a fresh map.",
        ),
        gazebo,
        GroupAction([rgbd]),
    ])
