from launch import LaunchDescription

from launch_ros.actions import Node

from ament_index_python.packages import get_package_share_directory

import os


def generate_launch_description():

    package_share = get_package_share_directory(
        'humanoid_imu'
    )

    broadcaster_config = os.path.join(
        package_share,
        'config',
        'pelvis_imu_broadcaster.yaml'
    )

    supervisor_config = os.path.join(
        package_share,
        'config',
        'pelvis_imu_supervisor.yaml'
    )

    return LaunchDescription([

        Node(
            package='humanoid_imu',
            executable='pelvis_imu_virtual_fixture',
            name='pelvis_imu_virtual_fixture',
            output='screen'
        ),

        Node(
            package='humanoid_imu',
            executable='pelvis_imu_broadcaster',
            name='pelvis_imu_broadcaster',
            output='screen',
            parameters=[broadcaster_config]
        ),

        Node(
            package='humanoid_imu',
            executable='pelvis_imu_supervisor',
            name='pelvis_imu_supervisor',
            output='screen',
            parameters=[supervisor_config]
        ),

    ])
