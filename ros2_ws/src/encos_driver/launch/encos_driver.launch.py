from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import LifecycleNode
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    params = LaunchConfiguration('params_file')
    return LaunchDescription([
        DeclareLaunchArgument(
            'params_file',
            default_value=PathJoinSubstitution([
                FindPackageShare('encos_driver'),
                'config',
                'robot1_single_usbcan_50hz.yaml',
            ]),
        ),
        LifecycleNode(
            package='encos_driver',
            executable='encos_driver_node',
            name='encos_driver_node',
            namespace='',
            parameters=[params],
            output='screen',
        ),
    ])
