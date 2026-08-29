from launch import LaunchDescription
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory

import os


def generate_launch_description():

    package_share = get_package_share_directory(
        'humanoid_microphone'
    )

    config_file = os.path.join(
        package_share,
        'config',
        'microphone_virtual_fixture.yaml'
    )

    return LaunchDescription([
        Node(
            package='humanoid_microphone',
            executable='microphone_array_virtual_fixture',
            name='microphone_array_virtual_fixture',
            output='screen',
            parameters=[config_file],
        )
    ])
