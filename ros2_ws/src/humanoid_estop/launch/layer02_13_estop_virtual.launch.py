from launch import LaunchDescription

from launch_ros.actions import Node

from ament_index_python.packages import (
    get_package_share_directory,
)

import os


def generate_launch_description():

    package_share = (
        get_package_share_directory(
            'humanoid_estop'
        )
    )

    config_file = os.path.join(
        package_share,
        'config',
        'estop_virtual.yaml',
    )

    return LaunchDescription([
        Node(
            package='humanoid_estop',
            executable='estop_driver',
            name='estop_driver_node',
            output='screen',
            parameters=[
                config_file,
            ],
        ),
    ])
