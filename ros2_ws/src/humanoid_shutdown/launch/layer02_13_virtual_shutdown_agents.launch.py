from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():

    jetson = Node(
        package='humanoid_shutdown',
        executable='virtual_shutdown_agent',
        name='jetson_shutdown_agent_node',
        output='screen',
        parameters=[
            {
                'target_name':
                    'jetson_orin_nx',

                'request_topic':
                    '/humanoid/system/shutdown/'
                    'jetson_request',

                'ack_topic':
                    '/humanoid/system/shutdown/'
                    'jetson_ack',

                'status_topic':
                    '/humanoid/system/shutdown/'
                    'jetson_status',

                'ack_delay_sec':
                    0.5,
            }
        ],
    )

    nanopc = Node(
        package='humanoid_shutdown',
        executable='virtual_shutdown_agent',
        name='nanopc_shutdown_agent_node',
        output='screen',
        parameters=[
            {
                'target_name':
                    'nanopc_t6',

                'request_topic':
                    '/humanoid/system/shutdown/'
                    'nanopc_request',

                'ack_topic':
                    '/humanoid/system/shutdown/'
                    'nanopc_ack',

                'status_topic':
                    '/humanoid/system/shutdown/'
                    'nanopc_status',

                'ack_delay_sec':
                    0.5,
            }
        ],
    )

    return LaunchDescription([
        jetson,
        nanopc,
    ])
