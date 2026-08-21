from launch import LaunchDescription
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory

import os


def generate_launch_description():
    package_share = get_package_share_directory("humanoid_perception")

    config_file = os.path.join(
        package_share,
        "config",
        "image_debug.yaml",
    )

    image_debug_node = Node(
        package="humanoid_perception",
        executable="image_debug_node",
        name="image_debug_node",
        output="screen",
        parameters=[config_file],
    )

    return LaunchDescription([
        image_debug_node,
    ])
