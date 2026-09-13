from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():

    jetson = Node(
        package='humanoid_shutdown',
        executable='shutdown_agent',
        name='jetson_shutdown_agent_node',
        output='screen',

        parameters=[
            {
                'target_role':
                    'jetson_orin_nx',

                'role_file':
                    '/tmp/humanoid_jetson_target_role',

                'request_topic':
                    '/humanoid/system/shutdown/'
                    'jetson_request',

                'ack_topic':
                    '/humanoid/system/shutdown/'
                    'jetson_ack',

                'status_topic':
                    '/humanoid/system/shutdown/'
                    'jetson_status',

                'request_timeout_sec':
                    1.0,

                'dry_run':
                    True,

                'execution_enabled':
                    False,
            }
        ],
    )

    nanopc = Node(
        package='humanoid_shutdown',
        executable='shutdown_agent',
        name='nanopc_shutdown_agent_node',
        output='screen',

        parameters=[
            {
                'target_role':
                    'nanopc_t6',

                'role_file':
                    '/tmp/humanoid_nanopc_target_role',

                'request_topic':
                    '/humanoid/system/shutdown/'
                    'nanopc_request',

                'ack_topic':
                    '/humanoid/system/shutdown/'
                    'nanopc_ack',

                'status_topic':
                    '/humanoid/system/shutdown/'
                    'nanopc_status',

                'request_timeout_sec':
                    1.0,

                'dry_run':
                    True,

                'execution_enabled':
                    False,
            }
        ],
    )

    return LaunchDescription([
        jetson,
        nanopc,
    ])
