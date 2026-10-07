#!/usr/bin/env python3
"""Launch the Bundle 2 SCRFD face detector node."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    default_config = os.path.join(
        get_package_share_directory('humanoid_perception'), 'config', 'face_detector.yaml')

    return LaunchDescription([
        DeclareLaunchArgument(
            'config_file', default_value=default_config,
            description='face_detector_node parameter file'),
        DeclareLaunchArgument(
            'log_level', default_value='info', description='ROS log level'),
        Node(
            package='humanoid_perception',
            executable='face_detector_node',
            name='face_detector_node',
            output='screen',
            parameters=[LaunchConfiguration('config_file')],
            arguments=['--ros-args', '--log-level', LaunchConfiguration('log_level')],
        ),
    ])
