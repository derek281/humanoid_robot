#!/usr/bin/env python3

"""Build an RGB-D map from aligned camera images and time-stamped odometry TF."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    """Launch RTAB-Map with the project camera and odometry interfaces."""
    arguments = [
        DeclareLaunchArgument("use_sim_time", default_value="true"),
        DeclareLaunchArgument("base_frame", default_value="base_footprint"),
        DeclareLaunchArgument(
            "odom_frame", default_value="odom",
            description="Odometry TF frame. Set to an empty string to use odom_topic.",
        ),
        DeclareLaunchArgument("odom_topic", default_value="/odom"),
        DeclareLaunchArgument("rgb_topic", default_value="/camera/color/image_raw"),
        DeclareLaunchArgument("depth_topic", default_value="/camera/depth/image_raw"),
        DeclareLaunchArgument("camera_info_topic", default_value="/camera/color/camera_info"),
        DeclareLaunchArgument("approx_sync", default_value="false"),
        DeclareLaunchArgument("max_sync_interval_sec", default_value="0.04"),
        DeclareLaunchArgument("rviz", default_value="false"),
        DeclareLaunchArgument("rtabmap_viz", default_value="false"),
        DeclareLaunchArgument(
            "database_path",
            default_value="~/.ros/humanoid_rgbd_mapping.db",
            description="Persistent RTAB-Map database. Use a new path to start a fresh map.",
        ),
        DeclareLaunchArgument(
            "rtabmap_args",
            default_value=(
                "--Rtabmap/DetectionRate 2.0 --Reg/Force3DoF true "
                "--Grid/Sensor 1 --Grid/3D false --Grid/CellSize 0.05 "
                "--Grid/RangeMax 8.0"
            ),
            description="Additional RTAB-Map arguments",
        ),
    ]
    official_launch = PathJoinSubstitution([
        FindPackageShare("rtabmap_launch"), "launch", "rtabmap.launch.py",
    ])
    mapping = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(official_launch),
        launch_arguments={
            "use_sim_time": LaunchConfiguration("use_sim_time"),
            "namespace": "rtabmap",
            "frame_id": LaunchConfiguration("base_frame"),
            "map_frame_id": "map",
            "odom_frame_id": LaunchConfiguration("odom_frame"),
            "odom_topic": LaunchConfiguration("odom_topic"),
            "publish_tf_map": "true",
            "visual_odometry": "false",
            "icp_odometry": "false",
            "rgb_topic": LaunchConfiguration("rgb_topic"),
            "depth_topic": LaunchConfiguration("depth_topic"),
            "camera_info_topic": LaunchConfiguration("camera_info_topic"),
            "rgbd_sync": "true",
            "depth": "false",
            "approx_rgbd_sync": LaunchConfiguration("approx_sync"),
            "approx_sync_max_interval": LaunchConfiguration("max_sync_interval_sec"),
            "approx_sync": "false",
            "qos": "2",
            "wait_for_transform": "0.3",
            "database_path": LaunchConfiguration("database_path"),
            "args": LaunchConfiguration("rtabmap_args"),
            "rviz": LaunchConfiguration("rviz"),
            "rtabmap_viz": LaunchConfiguration("rtabmap_viz"),
        }.items(),
    )
    return LaunchDescription([*arguments, mapping])
