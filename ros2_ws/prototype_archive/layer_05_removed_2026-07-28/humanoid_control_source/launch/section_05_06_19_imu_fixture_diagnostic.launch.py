#!/usr/bin/env python3

"""
Launch the isolated Section 05-06.19 pelvis-IMU diagnostic pipeline.

Functional blocks
-----------------
1. MuJoCo diagnostic fixture runtime.
2. joint_state_broadcaster.
3. pelvis_imu_broadcaster.
4. humanoid_state_aggregator.
5. pelvis_imu_estimator.

The MuJoCo runtime also requires controller-manager and robot-description
infrastructure.

Excluded
--------
- all effort-command controllers;
- both foot force-torque broadcasters;
- foot_contact_state_publisher;
- contact, COM, support and stability estimators;
- standing reference and balance controllers;
- standing command gate;
- fixed-foot balance reference controller.

The purpose is to isolate stationary detection and gyro-bias calibration.
"""

from typing import Dict, Optional

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    TimerAction,
)
from launch.launch_description_sources import (
    PythonLaunchDescriptionSource,
)
from launch.substitutions import (
    LaunchConfiguration,
    PathJoinSubstitution,
)
from launch_ros.substitutions import FindPackageShare


def include_package_launch(
    package_name: str,
    launch_filename: str,
    launch_arguments: Optional[Dict[str, object]] = None,
) -> IncludeLaunchDescription:
    """Include one launch file from a ROS package share directory."""

    arguments = launch_arguments or {}

    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution(
                [
                    FindPackageShare(package_name),
                    "launch",
                    launch_filename,
                ]
            )
        ),
        launch_arguments=arguments.items(),
    )


def generate_launch_description() -> LaunchDescription:
    """Create the deterministic Check 4 launch description."""

    use_sim_time = LaunchConfiguration(
        "use_sim_time"
    )

    simulation_arguments = {
        "use_sim_time": use_sim_time,
    }

    fixture_runtime = include_package_launch(
        package_name="humanoid_mujoco",
        launch_filename=(
            "asimov_mujoco_imu_fixture_runtime.launch.py"
        ),
    )

    # The aggregator may start before the broadcasters publish. It will
    # remain fail-closed until valid synchronized inputs arrive.
    aggregator = TimerAction(
        period=7.0,
        actions=[
            include_package_launch(
                package_name="humanoid_control",
                launch_filename="state_aggregator.launch.py",
                launch_arguments=simulation_arguments,
            )
        ],
    )

    # Start the estimator after the aggregator is discoverable.
    estimator = TimerAction(
        period=9.0,
        actions=[
            include_package_launch(
                package_name="humanoid_control",
                launch_filename="pelvis_imu_estimator_fixture.launch.py",
                launch_arguments=simulation_arguments,
            )
        ],
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="true",
                description=(
                    "Use the MuJoCo /clock topic. "
                    "Check 4 requires true."
                ),
            ),
            fixture_runtime,
            aggregator,
            estimator,
        ]
    )
