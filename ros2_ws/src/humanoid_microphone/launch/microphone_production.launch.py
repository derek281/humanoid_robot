import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():

    share_dir = get_package_share_directory(
        'humanoid_microphone'
    )

    broadcaster_config = os.path.join(
        share_dir,
        'config',
        'microphone_broadcaster.yaml'
    )

    supervisor_config = os.path.join(
        share_dir,
        'config',
        'microphone_supervisor.yaml'
    )


    broadcaster = Node(
        package='humanoid_microphone',
        executable='microphone_array_broadcaster',
        name='microphone_array_broadcaster',
        output='screen',
        parameters=[broadcaster_config],
    )


    supervisor = Node(
        package='humanoid_microphone',
        executable='microphone_array_supervisor',
        name='microphone_array_supervisor',
        output='screen',
        parameters=[supervisor_config],
    )


    return LaunchDescription([
        broadcaster,
        supervisor,
    ])
