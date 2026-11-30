#!/usr/bin/env python3
"""Launch the face perception stack: SCRFD detector + face observation layer."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    config_dir = os.path.join(get_package_share_directory('humanoid_perception'), 'config')
    log_level = LaunchConfiguration('log_level')

    return LaunchDescription([
        DeclareLaunchArgument(
            'detector_config', default_value=os.path.join(config_dir, 'face_detector.yaml')),
        DeclareLaunchArgument(
            'recognition_config',
            default_value=os.path.join(config_dir, 'face_recognition.yaml')),
        DeclareLaunchArgument('log_level', default_value='info'),
        Node(
            package='humanoid_perception',
            executable='face_detector_node',
            name='face_detector_node',
            output='screen',
            parameters=[LaunchConfiguration('detector_config')],
            arguments=['--ros-args', '--log-level', log_level],
        ),
        Node(
            package='humanoid_perception',
            executable='face_recognition_node',
            name='face_recognition_node',
            output='screen',
            parameters=[LaunchConfiguration('recognition_config')],
            arguments=['--ros-args', '--log-level', log_level],
        ),
    ])
