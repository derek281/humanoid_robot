from launch import LaunchDescription
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory
import os


def generate_launch_description():
    config = os.path.join(
        get_package_share_directory('humanoid_speaker'),
        'config',
        'speaker.yaml')

    return LaunchDescription([
        Node(
            package='humanoid_speaker',
            executable='speaker_output',
            name='speaker_output',
            output='screen',
            parameters=[config],
        )
    ])
