import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():

    share_dir = get_package_share_directory(
        'humanoid_stt'
    )

    config = os.path.join(
        share_dir,
        'config',
        'stt.yaml'
    )

    # Launches only the STT node; the microphone system and
    # audio_source_selector run separately.
    return LaunchDescription([
        Node(
            package='humanoid_stt',
            executable='stt_node',
            name='stt_node',
            output='screen',
            parameters=[config],
        ),
    ])
