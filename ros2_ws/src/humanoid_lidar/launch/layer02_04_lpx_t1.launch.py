#!/usr/bin/env python3

import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():

    package_share = get_package_share_directory(
        'humanoid_lidar'
    )

    lidar_config = os.path.join(
        package_share,
        'config',
        'lpx_t1_physical.yaml'
    )

    supervisor_config = os.path.join(
        package_share,
        'config',
        'lidar_supervisor_physical.yaml'
    )

    sllidar_node = Node(
        package='sllidar_ros2',
        executable='sllidar_node',
        name='sllidar_node',
        output='screen',

        parameters=[
            lidar_config
        ],

        remappings=[
            ('scan', '/lidar/scan'),
            ('start_motor', '/lidar/start_motor'),
            ('stop_motor', '/lidar/stop_motor'),
        ],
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
        sllidar_node,
        supervisor_node,
    ])
