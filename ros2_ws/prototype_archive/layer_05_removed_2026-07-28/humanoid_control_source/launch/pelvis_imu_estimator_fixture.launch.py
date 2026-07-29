#!/usr/bin/env python3

"""
Launch the pelvis IMU estimator for the constrained diagnostic fixture.

Parameter order
---------------
1. pelvis_imu_estimator.yaml
   Loads the complete normal estimator configuration.

2. pelvis_imu_estimator_fixture.yaml
   Overrides only stationary_max_joint_speed with 0.06 rad/s.

3. use_sim_time
   Uses the MuJoCo simulation clock.

This launch is diagnostic only and must not replace the normal estimator
launch file.
"""

from pathlib import Path

from ament_index_python.packages import (
    get_package_share_directory,
)
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    """Create the diagnostic fixture estimator launch."""

    package_share = Path(
        get_package_share_directory(
            "humanoid_control"
        )
    )

    normal_config = (
        package_share
        / "config"
        / "pelvis_imu_estimator.yaml"
    )

    fixture_override = (
        package_share
        / "config"
        / "pelvis_imu_estimator_fixture.yaml"
    )

    for required_file in (
        normal_config,
        fixture_override,
    ):
        if not required_file.is_file():
            raise FileNotFoundError(
                "Required pelvis IMU estimator configuration "
                f"is missing: {required_file}"
            )

    use_sim_time = LaunchConfiguration(
        "use_sim_time"
    )

    estimator = Node(
        package="humanoid_control",
        executable="pelvis_imu_estimator",
        name="pelvis_imu_estimator",
        output="screen",
        emulate_tty=True,

        # Later parameter files override earlier values.
        parameters=[
            str(normal_config),
            str(fixture_override),
            {
                "use_sim_time": use_sim_time,
            },
        ],
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="true",
                description=(
                    "Use the MuJoCo simulation clock."
                ),
            ),
            estimator,
        ]
    )
