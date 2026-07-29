#!/usr/bin/env python3

"""
Launch the Section 05-06.10 kinematic whole-body COM estimator.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Create the kinematic COM estimator launch description."""

    use_sim_time = LaunchConfiguration('use_sim_time')

    configuration_file = PathJoinSubstitution(
        [
            FindPackageShare('humanoid_control'),
            'config',
            'kinematic_com_estimator.yaml',
        ]
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                'use_sim_time',
                default_value='true',
                description=(
                    'Use MuJoCo /clock when true. '
                    'Use system time on the physical robot.'
                ),
            ),
            Node(
                package='humanoid_control',
                executable='kinematic_com_estimator',
                name='kinematic_com_estimator',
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
