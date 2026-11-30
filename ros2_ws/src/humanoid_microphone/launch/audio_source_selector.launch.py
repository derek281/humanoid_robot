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
        'audio_source_selector.yaml'
    )

    # Launches only the selector; microphone drivers and STT run separately.
    return LaunchDescription([
        Node(
            package='humanoid_microphone',
            executable='audio_source_selector',
            name='audio_source_selector',
            output='screen',
            parameters=[config],
        ),
    ])
