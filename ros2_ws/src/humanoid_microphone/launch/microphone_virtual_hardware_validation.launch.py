import os

from ament_index_python.packages import (
    get_package_share_directory,
)

from launch import LaunchDescription

from launch.actions import (
    DeclareLaunchArgument,
)

from launch.substitutions import (
    LaunchConfiguration,
)

from launch_ros.actions import Node


def generate_launch_description():

    share_dir = get_package_share_directory(
        'humanoid_microphone'
    )

    broadcaster_config = os.path.join(
        share_dir,
        'config',
        'microphone_virtual_hardware.yaml'
    )

    supervisor_config = os.path.join(
        share_dir,
        'config',
        'microphone_supervisor.yaml'
    )

    fault_mode = LaunchConfiguration(
        'fault_mode'
    )

    return LaunchDescription([

        DeclareLaunchArgument(
            'fault_mode',
            default_value='nominal',
        ),

        Node(
            package='humanoid_microphone',
            executable='microphone_array_broadcaster',
            name='microphone_array_broadcaster',
            output='screen',
            parameters=[
                broadcaster_config,
                {
                    'virtual_fault_mode':
                        fault_mode
                },
            ],
        ),

        Node(
            package='humanoid_microphone',
            executable='microphone_array_supervisor',
            name='microphone_array_supervisor',
            output='screen',
            parameters=[
                supervisor_config,
            ],
        ),

    ])
