import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():

    share_dir = get_package_share_directory(
        'humanoid_microphone'
    )

    config = os.path.join(
        share_dir,
        'config',
        'pc_microphone.yaml'
    )

    return LaunchDescription([
        Node(
            package='humanoid_microphone',
            executable='pc_microphone_node',
            name='pc_microphone_node',
            output='screen',
            parameters=[config],
        ),
    ])
