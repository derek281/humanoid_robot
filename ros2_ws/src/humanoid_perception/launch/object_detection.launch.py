from launch import LaunchDescription
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory

import os


def generate_launch_description():
    package_share = get_package_share_directory("humanoid_perception")

    config_file = os.path.join(
        package_share,
        "config",
        "object_detection.yaml",
    )

    object_detection_node = Node(
        package="humanoid_perception",
        executable="object_detection_node",
        name="object_detection_node",
        output="screen",
        parameters=[config_file],
    )

    return LaunchDescription([
        object_detection_node,
    ])
