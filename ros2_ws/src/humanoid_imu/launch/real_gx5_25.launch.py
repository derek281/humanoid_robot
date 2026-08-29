import os

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource

from launch_ros.actions import Node

from ament_index_python.packages import get_package_share_directory


def generate_launch_description():

    humanoid_imu_share = get_package_share_directory(
        'humanoid_imu'
    )

    microstrain_share = get_package_share_directory(
        'microstrain_inertial_driver'
    )

    microstrain_config = os.path.join(
        humanoid_imu_share,
        'config',
        'microstrain_gx5_25.yaml'
    )

    broadcaster_config = os.path.join(
        humanoid_imu_share,
        'config',
        'pelvis_imu_broadcaster.yaml'
    )

    supervisor_config = os.path.join(
        humanoid_imu_share,
        'config',
        'pelvis_imu_supervisor.yaml'
    )

    microstrain_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                microstrain_share,
                'launch',
                'microstrain_launch.py'
            )
        ),
        launch_arguments={
            'namespace': '/microstrain',
            'node_name': 'microstrain_inertial_driver',
            'debug': 'false',
            'params_file': microstrain_config
        }.items()
    )

    broadcaster = Node(
        package='humanoid_imu',
        executable='pelvis_imu_broadcaster',
        name='pelvis_imu_broadcaster',
        output='screen',
        parameters=[broadcaster_config]
    )

    supervisor = Node(
        package='humanoid_imu',
        executable='pelvis_imu_supervisor',
        name='pelvis_imu_supervisor',
        output='screen',
        parameters=[supervisor_config]
    )

    return LaunchDescription([
        microstrain_launch,
        broadcaster,
        supervisor
    ])
