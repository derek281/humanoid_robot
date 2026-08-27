#!/usr/bin/env python3
"""Launch Layer 02-03 RealSense stack plus deterministic acceptance gate."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    pkg_share = get_package_share_directory('humanoid_realsense')

    base_launch = os.path.join(
        pkg_share,
        'launch',
        'layer02_03_realsense.launch.py',
    )

    default_driver_config = os.path.join(
        pkg_share,
        'config',
        'realsense_driver.yaml',
    )

    default_supervisor_config = os.path.join(
        pkg_share,
        'config',
        'realsense_supervisor.yaml',
    )

    acceptance_config = os.path.join(
        pkg_share,
        'config',
        'realsense_acceptance.yaml',
    )

    serial_no = LaunchConfiguration('serial_no')
    device_type = LaunchConfiguration('device_type')
    usb_port_id = LaunchConfiguration('usb_port_id')

    driver_config = LaunchConfiguration('driver_config')
    supervisor_config = LaunchConfiguration('supervisor_config')

    initial_reset = LaunchConfiguration('initial_reset')

    enable_pointcloud = LaunchConfiguration('enable_pointcloud')
    enable_imu = LaunchConfiguration('enable_imu')
    unite_imu_method = LaunchConfiguration('unite_imu_method')

    rosbag_filename = LaunchConfiguration('rosbag_filename')
    rosbag_loop = LaunchConfiguration('rosbag_loop')

    camera = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(base_launch),
        launch_arguments={
            'serial_no': serial_no,
            'device_type': device_type,
            'usb_port_id': usb_port_id,

            'driver_config': driver_config,
            'supervisor_config': supervisor_config,

            'initial_reset': initial_reset,

            'enable_pointcloud': enable_pointcloud,
            'enable_imu': enable_imu,
            'unite_imu_method': unite_imu_method,

            'rosbag_filename': rosbag_filename,
            'rosbag_loop': rosbag_loop,
        }.items(),
    )

    acceptance = Node(
        package='humanoid_realsense',
        executable='realsense_acceptance_node',
        name='realsense_acceptance_node',
        output='screen',
        parameters=[acceptance_config],
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'serial_no',
            default_value='',
        ),

        DeclareLaunchArgument(
            'device_type',
            default_value='',
        ),

        DeclareLaunchArgument(
            'usb_port_id',
            default_value='',
        ),

        DeclareLaunchArgument(
            'driver_config',
            default_value=default_driver_config,
        ),

        DeclareLaunchArgument(
            'supervisor_config',
            default_value=default_supervisor_config,
        ),

        DeclareLaunchArgument(
            'initial_reset',
            default_value='false',
        ),

        DeclareLaunchArgument(
            'enable_pointcloud',
            default_value='true',
        ),

        DeclareLaunchArgument(
            'enable_imu',
            default_value='false',
        ),

        DeclareLaunchArgument(
            'unite_imu_method',
            default_value='2',
        ),

        DeclareLaunchArgument(
            'rosbag_filename',
            default_value="''",
        ),

        DeclareLaunchArgument(
            'rosbag_loop',
            default_value='false',
        ),

        camera,
        acceptance,
    ])
