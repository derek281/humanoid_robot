from launch import LaunchDescription
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory
import os


def generate_launch_description():
    config = os.path.join(
        get_package_share_directory('humanoid_bms'), 'config', 'bms_virtual.yaml'
    )
    return LaunchDescription([
        Node(
            package='humanoid_bms',
            executable='bms_driver',
            name='bms_driver_node',
            output='screen',
            parameters=[config],
        )
    ])
