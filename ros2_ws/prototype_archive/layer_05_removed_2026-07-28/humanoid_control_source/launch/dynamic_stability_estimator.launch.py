#!/usr/bin/env python3

"""Launch the Section 05-06.12 dynamic stability estimator."""

from ament_index_python.packages import (
    get_package_share_directory,
)
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    """Create the launch description."""

    use_sim_time = LaunchConfiguration(
        'use_sim_time'
    )

    configuration_path = (
        get_package_share_directory(
            'humanoid_control'
        )
        + '/config/'
        + 'dynamic_stability_estimator.yaml'
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                'use_sim_time',
                default_value='true',
                description=(
                    'Use the ROS simulation clock '
                    'published by MuJoCo.'
                ),
            ),
            Node(
                package='humanoid_control',
                executable=(
                    'dynamic_stability_estimator'
                ),
                name=(
                    'dynamic_stability_estimator'
                ),
                output='screen',
                parameters=[
                    configuration_path,
                    {
                        'use_sim_time': (
                            use_sim_time
                        )
                    },
                ],
            ),
        ]
    )
