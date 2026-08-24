#!/usr/bin/env python3

import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    LogInfo,
    SetEnvironmentVariable,
    TimerAction,
)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

def generate_launch_description():
    use_sim_time = LaunchConfiguration("use_sim_time")
    rviz = LaunchConfiguration("rviz")
    rtabmap_viz = LaunchConfiguration("rtabmap_viz")
    database_path = LaunchConfiguration("database_path")
    rtabmap_args = LaunchConfiguration("rtabmap_args")

    gazebo_launch_file = os.path.join(
        get_package_share_directory("humanoid_gazebo"),
        "launch",
        "humanoid_mobile_base_world.launch.py",
    )

    official_rtabmap_launch_file = os.path.join(
        get_package_share_directory("rtabmap_launch"),
        "launch",
        "rtabmap.launch.py",
    )

    # Start the custom Gazebo robot and all simulated sensors.
    gazebo_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(gazebo_launch_file),
    )

    # Start RTAB-Map after Gazebo, the robot, TF, odometry and camera
    # have had sufficient time to initialize.
    rtabmap_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            official_rtabmap_launch_file
        ),
        launch_arguments={
            # Runtime mode
            "use_sim_time": use_sim_time,
            "localization": "false",
            "namespace": "rtabmap",

            # Robot and map frames
            "frame_id": "base_footprint",
            "map_frame_id": "map",
            "map_topic": "map",

            # External Gazebo odometry
            "odom_topic": "/odom",
            "odom_frame_id": "",

            # RTAB-Map publishes only map -> odom.
            "publish_tf_map": "true",

            # Do not start RTAB-Map odometry nodes.
            "visual_odometry": "false",
            "icp_odometry": "false",
            "publish_tf_odom": "false",

            # RGB-D input
            "stereo": "false",
            "rgb_topic": "/camera/color/image_raw",
            "depth_topic": "/camera/depth/image_raw",
            "camera_info_topic": "/camera/color/camera_info",

            # Gazebo publishes matching RGB/depth timestamps.
            "approx_sync": "false",
            "rgbd_sync": "false",

            # Current RTAB-Map queue parameters.
            "topic_queue_size": "10",
            "sync_queue_size": "10",

            # Raw image transport.
            "compressed": "false",

            # Camera and odometry QoS.
            "qos": "0",

            # Do not use LiDAR for this RGB-D-only test.
            "subscribe_scan": "false",
            "subscribe_scan_cloud": "false",

            # Transform timeout.
            "wait_for_transform": "0.3",

            # Persistent database.
            "database_path": database_path,

            # RTAB-Map command-line parameters.
            "args": rtabmap_args,

            # Optional graphical tools.
            "rviz": rviz,
            "rtabmap_viz": rtabmap_viz,
        }.items(),
    )

    delayed_rtabmap_start = TimerAction(
        period=15.0,
        actions=[
            LogInfo(
                msg=(
                    "Starting RTAB-Map after Gazebo "
                    "initialization delay..."
                )
            ),
            rtabmap_launch,
        ],
    )

    default_database = os.path.expanduser(
        "~/.ros/humanoid_rgbd_mapping.db"
    )

    return LaunchDescription([
        SetEnvironmentVariable(
            name="GAZEBO_MODEL_DATABASE_URI",
            value="",
        ),

        DeclareLaunchArgument(
            "use_sim_time",
            default_value="true",
            description="Use Gazebo simulation time",
        ),

        DeclareLaunchArgument(
            "rviz",
            default_value="false",
            description="Start RViz2",
        ),

        DeclareLaunchArgument(
            "rtabmap_viz",
            default_value="false",
            description="Start the RTAB-Map GUI",
        ),

        DeclareLaunchArgument(
            "database_path",
            default_value=default_database,
            description="RTAB-Map database file",
        ),

        DeclareLaunchArgument(
            "rtabmap_args",
            default_value=(
                "--delete_db_on_start "
                "--Rtabmap/DetectionRate 2.0 "
                "--Reg/Force3DoF true "
                "--Grid/FromDepth true "
                "--Grid/3D false "
                "--Grid/CellSize 0.05 "
                "--Grid/RangeMax 8.0"
            ),
            description=(
                "RTAB-Map parameters. Remove "
                "--delete_db_on_start to resume a database."
            ),
        ),

        gazebo_launch,
        delayed_rtabmap_start,
    ])
