import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():

    share_dir = get_package_share_directory(
        'humanoid_microphone'
    )

    fixture_config = os.path.join(
        share_dir,
        'config',
        'microphone_virtual_fixture.yaml'
    )

    supervisor_config = os.path.join(
        share_dir,
        'config',
        'microphone_supervisor.yaml'
    )

    return LaunchDescription([

        Node(
            package='humanoid_microphone',
            executable='microphone_array_virtual_fixture',
            name='microphone_array_virtual_fixture',
            output='screen',
            parameters=[fixture_config],
        ),

        Node(
            package='humanoid_microphone',
            executable='microphone_array_supervisor',
            name='microphone_array_supervisor',
            output='screen',
            parameters=[supervisor_config],
        ),

    ])
