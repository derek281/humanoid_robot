from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    use_sim_time = LaunchConfiguration('use_sim_time')

    config_file = PathJoinSubstitution([
        FindPackageShare('humanoid_power_monitor'),
        'config',
        'power_monitor.yaml',
    ])

    return LaunchDescription([
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='false',
        ),
        Node(
            package='humanoid_power_monitor',
            executable='power_monitor_node',
            name='power_monitor_node',
            output='screen',
            parameters=[
                config_file,
                {'use_sim_time': use_sim_time},
            ],
        ),
    ])
