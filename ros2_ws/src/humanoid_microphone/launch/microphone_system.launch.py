import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


# Microphone system:
#
#   microphone_array_broadcaster -> /microphone_array/audio/asr
#   pc_microphone_node           -> /pc_microphone/audio/asr
#   audio_source_selector        -> /stt/audio/input  (relays one of the above)
#
# Each node can be disabled so the same file serves the Jetson (XVF3800),
# the WinDevPC (PC microphone + selector) and local development.
#
# Jetson:
#   ros2 launch humanoid_microphone microphone_system.launch.py \
#     enable_xvf3800:=true enable_pc_microphone:=false enable_selector:=false
#
# WinDevPC:
#   ros2 launch humanoid_microphone microphone_system.launch.py \
#     enable_xvf3800:=false enable_pc_microphone:=true enable_selector:=true \
#     selected_source:=pc


def generate_launch_description():

    share_dir = get_package_share_directory(
        'humanoid_microphone'
    )

    broadcaster_config = os.path.join(
        share_dir,
        'config',
        'microphone_broadcaster.yaml'
    )

    pc_microphone_config = os.path.join(
        share_dir,
        'config',
        'pc_microphone.yaml'
    )

    selector_config = os.path.join(
        share_dir,
        'config',
        'audio_source_selector.yaml'
    )

    enable_xvf3800 = LaunchConfiguration('enable_xvf3800')
    enable_pc_microphone = LaunchConfiguration('enable_pc_microphone')
    enable_selector = LaunchConfiguration('enable_selector')
    selected_source = LaunchConfiguration('selected_source')

    return LaunchDescription([

        DeclareLaunchArgument(
            'enable_xvf3800',
            default_value='true',
            description='Start microphone_array_broadcaster (XVF3800)',
        ),

        DeclareLaunchArgument(
            'enable_pc_microphone',
            default_value='true',
            description='Start pc_microphone_node (WSLg PulseAudio microphone)',
        ),

        DeclareLaunchArgument(
            'enable_selector',
            default_value='true',
            description='Start audio_source_selector (-> /stt/audio/input)',
        ),

        DeclareLaunchArgument(
            'selected_source',
            default_value='none',
            choices=['xvf3800', 'pc', 'none'],
            description='Initial selected_source of audio_source_selector',
        ),

        Node(
            package='humanoid_microphone',
            executable='microphone_array_broadcaster',
            name='microphone_array_broadcaster',
            output='screen',
            parameters=[broadcaster_config],
            condition=IfCondition(enable_xvf3800),
        ),

        Node(
            package='humanoid_microphone',
            executable='pc_microphone_node',
            name='pc_microphone_node',
            output='screen',
            parameters=[pc_microphone_config],
            condition=IfCondition(enable_pc_microphone),
        ),

        Node(
            package='humanoid_microphone',
            executable='audio_source_selector',
            name='audio_source_selector',
            output='screen',
            parameters=[
                selector_config,
                {
                    # Always a string; the selector validates the value.
                    'selected_source':
                        ParameterValue(selected_source, value_type=str),
                },
            ],
            condition=IfCondition(enable_selector),
        ),

    ])
