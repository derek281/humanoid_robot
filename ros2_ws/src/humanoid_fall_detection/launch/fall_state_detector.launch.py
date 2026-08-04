from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    use_sim_time = LaunchConfiguration('use_sim_time')

    configuration = PathJoinSubstitution([
        FindPackageShare('humanoid_fall_detection'),
        'config',
        'fall_state_detector.yaml',
    ])

    return LaunchDescription([
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='false',
        ),
        Node(
            package='humanoid_fall_detection',
            executable='fall_state_detector_node',
            name='fall_state_detector_node',
            output='screen',
            parameters=[
                configuration,
                {'use_sim_time': use_sim_time},
            ],
        ),
    ])
