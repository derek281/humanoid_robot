import os

from launch import LaunchDescription
from launch_ros.actions import Node

from ament_index_python.packages import (
    get_package_share_directory,
)


def generate_launch_description():

    package_share = get_package_share_directory(
        'humanoid_shutdown'
    )

    config_file = os.path.join(
        package_share,
        'config',
        'shutdown_coordinator_virtual.yaml',
    )

    return LaunchDescription([
        Node(
            package='humanoid_shutdown',
            executable='shutdown_coordinator',
            name='shutdown_coordinator_node',
            output='screen',
            parameters=[
                config_file,
            ],
        ),
    ])
