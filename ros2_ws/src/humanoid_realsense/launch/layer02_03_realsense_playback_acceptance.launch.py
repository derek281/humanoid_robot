#!/usr/bin/env python3
"""Deterministic Layer 02-03 acceptance using a RealSense .bag virtual device."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    pkg_share = get_package_share_directory('humanoid_realsense')

    acceptance_launch = os.path.join(
        pkg_share,
        'launch',
        'layer02_03_realsense_acceptance.launch.py',
    )

    playback_driver_config = os.path.join(
        pkg_share,
        'config',
        'realsense_playback.yaml',
    )

    playback_supervisor_config = os.path.join(
        pkg_share,
        'config',
        'realsense_supervisor_playback.yaml',
    )

    rosbag_filename = LaunchConfiguration('rosbag_filename')
    rosbag_loop = LaunchConfiguration('rosbag_loop')
    enable_pointcloud = LaunchConfiguration('enable_pointcloud')

    stack = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(acceptance_launch),
        launch_arguments={
            'driver_config': playback_driver_config,
            'supervisor_config': playback_supervisor_config,

            'serial_no': '',
            'device_type': '',
            'usb_port_id': '',

            'initial_reset': 'false',

            'enable_pointcloud': enable_pointcloud,
            'enable_imu': 'false',

            'rosbag_filename': rosbag_filename,
            'rosbag_loop': rosbag_loop,
        }.items(),
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'rosbag_filename',
            description='Absolute path to a librealsense .bag recording.',
        ),

        DeclareLaunchArgument(
            'rosbag_loop',
            default_value='false',
        ),

        DeclareLaunchArgument(
            'enable_pointcloud',
            default_value='false',
        ),

        stack,
    ])
