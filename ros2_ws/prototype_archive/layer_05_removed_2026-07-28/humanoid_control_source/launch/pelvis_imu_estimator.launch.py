#!/usr/bin/env python3

"""
Launch the ASIMOV v1 pelvis IMU estimator.

The launch file loads the shared YAML configuration and allows simulation
time to be enabled without changing the configuration file.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare
from launch.substitutions import PathJoinSubstitution


def generate_launch_description() -> LaunchDescription:
    """Build the pelvis IMU estimator launch description."""

    use_sim_time = LaunchConfiguration('use_sim_time')

    configuration_file = PathJoinSubstitution(
        [
            FindPackageShare('humanoid_control'),
            'config',
            'pelvis_imu_estimator.yaml',
        ]
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                'use_sim_time',
                default_value='true',
                description=(
                    'Use /clock from MuJoCo when true. '
                    'Use the system clock on the physical robot.'
                ),
            ),
            Node(
                package='humanoid_control',
                executable='pelvis_imu_estimator',
                name='pelvis_imu_estimator',
                output='screen',
                emulate_tty=True,
                parameters=[
                    configuration_file,
                    {
                        'use_sim_time': ParameterValue(
                            use_sim_time,
                            value_type=bool,
                        )
                    },
                ],
            ),
        ]
    )
