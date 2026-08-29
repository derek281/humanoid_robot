import os

from ament_index_python.packages import (
    get_package_share_directory,
)

from launch import LaunchDescription

from launch.actions import (
    EmitEvent,
    LogInfo,
    RegisterEventHandler,
)

from launch.event_handlers import (
    OnProcessExit,
)

from launch.events import Shutdown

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
        parameters=[
            broadcaster_config,
            {
                'virtual_fault_mode':
                    'nominal'
            },
        ],
    )


    supervisor = Node(
        package='humanoid_microphone',
        executable='microphone_array_supervisor',
        name='microphone_array_supervisor',
        output='screen',
        parameters=[
            supervisor_config,
        ],
    )


    acceptance = Node(
        package='humanoid_microphone',
        executable='microphone_array_acceptance',
        name='microphone_array_acceptance',
        output='screen',
        parameters=[
            acceptance_config,

            # Prevent the old 3-second negative-test
            # timeout from affecting this test.
            {
                'timeout_sec': 30.0,
            },
        ],
    )


    stop_handler = RegisterEventHandler(
        OnProcessExit(
            target_action=acceptance,
            on_exit=[
                LogInfo(
                    msg=(
                        'Virtual XVF3800 '
                        'acceptance finished.'
                    )
                ),

                EmitEvent(
                    event=Shutdown(
                        reason=(
                            'Virtual XVF3800 '
                            'acceptance completed'
                        )
                    )
                ),
            ],
        )
    )


    return LaunchDescription([
        broadcaster,
        supervisor,
        acceptance,
        stop_handler,
    ])
