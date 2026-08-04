from launch import LaunchDescription
from launch.actions import EmitEvent
from launch.actions import RegisterEventHandler
from launch.events import Shutdown
from launch.event_handlers import OnProcessExit
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    configuration = PathJoinSubstitution([
        FindPackageShare('humanoid_fall_detection'),
        'config',
        'fall_state_detector.yaml',
    ])

    detector = Node(
        package='humanoid_fall_detection',
        executable='fall_state_detector_node',
        name='fall_state_detector_node',
        output='screen',
        parameters=[
            configuration,
            {
                'use_sim_time': False,
                'floating_base_topic':
                    '/test/humanoid/state/floating_base',
                'contact_topic':
                    '/test/humanoid/state/contact',
                'fall_state_topic':
                    '/test/humanoid/state/fall',
                'diagnostics_topic':
                    '/test/diagnostics',
            },
        ],
    )

    test_runner = Node(
        package='humanoid_fall_detection',
        executable='deterministic_fall_state_test',
        name='deterministic_fall_state_test',
        output='screen',
        parameters=[
            {'use_sim_time': False},
        ],
    )

    shutdown_when_test_finishes = RegisterEventHandler(
        OnProcessExit(
            target_action=test_runner,
            on_exit=[
                EmitEvent(
                    event=Shutdown(
                        reason=(
                            'Layer 03-06.06 deterministic '
                            'test completed'
                        ),
                    ),
                ),
            ],
        )
    )

    return LaunchDescription([
        detector,
        test_runner,
        shutdown_when_test_finishes,
    ])
