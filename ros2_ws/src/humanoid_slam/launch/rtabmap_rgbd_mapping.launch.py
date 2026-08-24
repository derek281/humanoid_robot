#!/usr/bin/env python3

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

def generate_launch_description():
    use_sim_time = LaunchConfiguration("use_sim_time")
    rviz = LaunchConfiguration("rviz")
    rtabmap_viz = LaunchConfiguration("rtabmap_viz")

    official_launch = os.path.join(
        get_package_share_directory("rtabmap_launch"),
        "launch",
        "rtabmap.launch.py",
    )

    database_path = os.path.expanduser(
        "~/.ros/humanoid_rgbd_mapping.db"
    )

    rtabmap = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(official_launch),
        launch_arguments={
            # Runtime
            "use_sim_time": use_sim_time,
            "localization": "false",
            "namespace": "rtabmap",

            # Robot and TF frames
            "frame_id": "base_footprint",
            "map_frame_id": "map",

            # Keep this empty so RTAB-Map reads the /odom topic.
            "odom_frame_id": "",
            "odom_topic": "/odom",

            # RTAB-Map publishes map -> odom.
            "publish_tf_map": "true",

            # Do not start another odometry estimator.
            "visual_odometry": "false",
            "icp_odometry": "false",
            "publish_tf_odom": "false",

            # Gazebo RGB, depth and CameraInfo have matching timestamps.
            "approx_sync": "false",
            "rgbd_sync": "false",
            "topic_queue_size": "10",
            "sync_queue_size": "10",

            # Gazebo RGB-D camera topics
            "rgb_topic": "/camera/color/image_raw",
            "depth_topic": "/camera/depth/image_raw",
            "camera_info_topic": "/camera/color/camera_info",

            # Do not subscribe to LiDAR in this visual-only test.
            "subscribe_scan": "false",
            "subscribe_scan_cloud": "false",

            # Use raw camera topics.
            "compressed": "false",
            "qos": "0",

            # Start a new database for each test run.
            "database_path": database_path,
            "args": "--delete_db_on_start",

            # Optional visualization
            "rviz": rviz,
            "rtabmap_viz": rtabmap_viz,
        }.items(),
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            "use_sim_time",
            default_value="true",
            description="Use Gazebo simulation time",
        ),

        DeclareLaunchArgument(
            "rviz",
            default_value="false",
            description="Start RViz2 with RTAB-Map configuration",
        ),

        DeclareLaunchArgument(
            "rtabmap_viz",
            default_value="false",
            description="Start the RTAB-Map graphical interface",
        ),

        rtabmap,
    ])
