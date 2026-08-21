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

    object_detection_config = os.path.join(
        package_share,
        "config",
        "object_detection.yaml",
    )

    fake_camera_node = Node(
        package="humanoid_perception",
        executable="fake_camera_node",
        name="fake_camera_node",
        output="screen",
        parameters=[fake_camera_config],
    )

    object_detection_node = Node(
        package="humanoid_perception",
        executable="object_detection_node",
        name="object_detection_node",
        output="screen",
        parameters=[object_detection_config],
    )

    return LaunchDescription([
        fake_camera_node,
        object_detection_node,
    ])
