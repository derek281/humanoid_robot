from launch import LaunchDescription
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory

import os


def generate_launch_description():
    package_share = get_package_share_directory("humanoid_perception")

    fake_camera_config = os.path.join(
        package_share,
        "config",
        "fake_camera.yaml",
    )

    image_debug_config = os.path.join(
        package_share,
        "config",
        "image_debug.yaml",
    )

    fake_camera_node = Node(
        package="humanoid_perception",
        executable="fake_camera_node",
        name="fake_camera_node",
        output="screen",
        parameters=[fake_camera_config],
    )

    image_debug_node = Node(
        package="humanoid_perception",
        executable="image_debug_node",
        name="image_debug_node",
        output="screen",
        parameters=[image_debug_config],
    )

    return LaunchDescription([
        fake_camera_node,
        image_debug_node,
    ])
