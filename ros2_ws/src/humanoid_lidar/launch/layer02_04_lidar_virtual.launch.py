#!/usr/bin/env python3

import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():

    package_share = get_package_share_directory(
        'humanoid_lidar'
    )

    supervisor_config = os.path.join(
        package_share,
        'config',
        'lidar_supervisor_virtual.yaml'
    )

    fixture_node = Node(
        package='humanoid_lidar',
        executable='lidar_virtual_fixture_node',
        name='lidar_virtual_fixture_node',
        output='screen',
        parameters=[{'fault_mode': LaunchConfiguration('fault_mode')}],
    )

    supervisor_node = Node(
        package='humanoid_lidar',
        executable='lidar_supervisor_node',
        name='lidar_supervisor_node',
        output='screen',

        parameters=[
            supervisor_config
        ],
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'fault_mode',
            default_value='none',
            description='Virtual LiDAR fault injection mode'
        ),

        fixture_node,
        supervisor_node,
    ])
