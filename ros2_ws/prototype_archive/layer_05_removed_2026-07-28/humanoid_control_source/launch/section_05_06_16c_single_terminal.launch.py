#!/usr/bin/env python3

"""
Launch the complete Section 05-06.16 MuJoCo standing-state pipeline.

This launcher starts:

1. The validated floating-base MuJoCo state-sensor runtime.
2. Joint-state and pelvis-IMU broadcasters.
3. The complete F/T-independent standing estimator chain.
4. The standing-reference and high-level balance-command chain.
5. The standing-command safety gate.

Safety policy
-------------
- safe_effort_controller remains inactive.
- standing_command_gate starts DISARMED.
- No mandatory estimator/controller consumes foot F/T, force-z, or CoP.
- This launcher does not activate a joint-effort command path.
- Every required process is started exactly once by this launcher.
"""

from typing import Dict, Optional

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
)
from launch.launch_description_sources import (
    PythonLaunchDescriptionSource,
)
from launch.substitutions import (
    LaunchConfiguration,
    PathJoinSubstitution,
)
from launch_ros.substitutions import FindPackageShare


def include_launch(
    package_name: str,
    launch_filename: str,
    launch_arguments: Optional[Dict[str, object]] = None,
) -> IncludeLaunchDescription:
    """Create one package-share-based launch inclusion."""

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
    """Create the complete Section 05-06.16 launch description."""

    use_sim_time = LaunchConfiguration("use_sim_time")

    simulation_time_argument = {
        "use_sim_time": use_sim_time,
    }

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="true",
                description=(
                    "Use the MuJoCo /clock topic for the complete "
                    "standing-state pipeline."
                ),
            ),

            # ----------------------------------------------------------
            # Correct MuJoCo base runtime.
            #
            # This runtime starts:
            # - MuJoCo ros2_control;
            # - controller_manager;
            # - joint_state_broadcaster;
            # - pelvis_imu_broadcaster;
            # - safe_effort_controller in the inactive state.
            # ----------------------------------------------------------
            include_launch(
                "humanoid_mujoco",
                "asimov_mujoco_state_sensors.launch.py",
            ),

            # ----------------------------------------------------------
            # Required F/T-independent standing-state pipeline.
            # ----------------------------------------------------------
            include_launch(
                "humanoid_control",
                "state_aggregator.launch.py",
                simulation_time_argument,
            ),
            include_launch(
                "humanoid_control",
                "pelvis_imu_estimator.launch.py",
                simulation_time_argument,
            ),
            include_launch(
                "humanoid_control",
                "contact_state_estimator.launch.py",
                simulation_time_argument,
            ),
            include_launch(
                "humanoid_control",
                "kinematic_com_estimator.launch.py",
                simulation_time_argument,
            ),
            include_launch(
                "humanoid_control",
                "support_polygon_estimator.launch.py",
                simulation_time_argument,
            ),
            include_launch(
                "humanoid_control",
                "dynamic_stability_estimator.launch.py",
                simulation_time_argument,
            ),
            include_launch(
                "humanoid_control",
                "standing_reference_generator.launch.py",
                simulation_time_argument,
            ),
            include_launch(
                "humanoid_control",
                "standing_balance_controller.launch.py",
                simulation_time_argument,
            ),
            include_launch(
                "humanoid_control",
                "standing_command_gate.launch.py",
                simulation_time_argument,
            ),
        ]
    )
