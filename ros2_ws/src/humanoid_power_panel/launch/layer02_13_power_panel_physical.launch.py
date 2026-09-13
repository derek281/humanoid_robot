from launch import LaunchDescription

from launch_ros.actions import Node

from ament_index_python.packages import (
    get_package_share_directory,
)

import os


def generate_launch_description():

    package_share = (
        get_package_share_directory(
            'humanoid_power_panel'
        )
    )

    config_file = os.path.join(
        package_share,
        'config',
        'power_panel_physical.yaml',
    )

    return LaunchDescription([
        Node(
            package='humanoid_power_panel',
            executable='power_panel_driver',
            name='power_panel_driver_node',
            output='screen',
            parameters=[
                config_file,
            ],
        ),
    ])
