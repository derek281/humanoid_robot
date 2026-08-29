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
        'microphone_usb_control.yaml'
    )

    return LaunchDescription([

        Node(
            package='humanoid_microphone',
            executable='microphone_array_usb_control_probe',
            name='microphone_array_usb_control_probe',
            output='screen',
            parameters=[config],
        ),

    ])
