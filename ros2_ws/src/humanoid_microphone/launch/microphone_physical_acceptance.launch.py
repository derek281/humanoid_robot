import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import EmitEvent
from launch.actions import LogInfo
from launch.actions import RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown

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

    acceptance_config = os.path.join(
        share_dir,
        'config',
        'microphone_acceptance.yaml'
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


    acceptance = Node(
        package='humanoid_microphone',
        executable='microphone_array_acceptance',
        name='microphone_array_acceptance',
        output='screen',
        parameters=[acceptance_config],
    )


    stop_after_acceptance = RegisterEventHandler(
        OnProcessExit(
            target_action=acceptance,
            on_exit=[
                LogInfo(
                    msg='Physical microphone acceptance finished.'
                ),
                EmitEvent(
                    event=Shutdown(
                        reason='Physical microphone acceptance complete'
                    )
                ),
            ],
        )
    )


    return LaunchDescription([
        broadcaster,
        supervisor,
        acceptance,
        stop_after_acceptance,
    ])
