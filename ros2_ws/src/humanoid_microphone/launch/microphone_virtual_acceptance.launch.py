import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import EmitEvent
from launch.actions import LogInfo
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch_ros.actions import Node
from launch.actions import RegisterEventHandler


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

    acceptance_config = os.path.join(
        share_dir,
        'config',
        'microphone_acceptance.yaml'
    )

    fixture = Node(
        package='humanoid_microphone',
        executable='microphone_array_virtual_fixture',
        name='microphone_array_virtual_fixture',
        output='screen',
        parameters=[fixture_config],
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

    shutdown_when_finished = RegisterEventHandler(
        OnProcessExit(
            target_action=acceptance,
            on_exit=[
                LogInfo(
                    msg='Microphone acceptance process finished.'
                ),
                EmitEvent(
                    event=Shutdown(
                        reason='Microphone acceptance completed'
                    )
                ),
            ],
        )
    )

    return LaunchDescription([
        fixture,
        supervisor,
        acceptance,
        shutdown_when_finished,
    ])
