#!/usr/bin/env python3

import os

from ament_index_python.packages import (
    get_package_share_directory,
)

from launch import LaunchDescription

from launch_ros.actions import Node


def generate_launch_description():

    package_share = (
        get_package_share_directory(
            'humanoid_perception'
        )
    )

    config_file = os.path.join(
        package_share,
        'config',
        'face_detector.yaml'
    )

    return LaunchDescription([

        Node(
            package='humanoid_perception',

            executable='face_detector_node',

            name='face_detector_node',

            output='screen',

            parameters=[
                config_file
            ],
        ),

    ])
