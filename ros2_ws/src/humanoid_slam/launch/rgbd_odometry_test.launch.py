#!/usr/bin/env python3

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    use_sim_time = LaunchConfiguration("use_sim_time")

    return LaunchDescription([
        DeclareLaunchArgument(
            "use_sim_time",
            default_value="true",
            description="Use the Gazebo simulation clock",
        ),

        Node(
            package="rtabmap_odom",
            executable="rgbd_odometry",
            name="rgbd_odometry",
            output="screen",

            parameters=[{
                "use_sim_time": use_sim_time,

                # Robot pose frame.
                "frame_id": "base_footprint",

                # Separate visual-odometry coordinate frame.
                "odom_frame_id": "rgbd_odom",

                # Gazebo already publishes odom -> base_footprint.
                "publish_tf": False,

                # Gazebo RGB, depth and CameraInfo have identical stamps.
                "approx_sync": False,

                # Input subscriber queues.
                "topic_queue_size": 10,
                "sync_queue_size": 10,
            }],

            remappings=[
                (
                    "rgb/image",
                    "/camera/color/image_raw",
                ),
                (
                    "depth/image",
                    "/camera/depth/image_raw",
                ),
                (
                    "rgb/camera_info",
                    "/camera/color/camera_info",
                ),
                (
                    "odom",
                    "/rgbd_odom",
                ),
            ],
        ),
    ])
