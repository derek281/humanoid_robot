from launch import LaunchDescription

from launch_ros.actions import Node

from ament_index_python.packages import get_package_share_directory

import os


def generate_launch_description():

    package_share = get_package_share_directory(
        "humanoid_control"
    )

    config = os.path.join(
        package_share,
        "config",
        "standing_position_balance.yaml",
    )

    return LaunchDescription(
        [
            Node(
                package="humanoid_control",
                executable="standing_position_balance_node",
                name="standing_position_balance_node",
                output="screen",
                parameters=[config],
            ),
        ]
    )
