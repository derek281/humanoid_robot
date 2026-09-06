# ============================================================
# Layer 05-05.12
# Humanoid WBC MuJoCo validation runtime
#
# Derived from the historical MuJoCo position runtime.
#
# Dashboard actuator-command clients are deliberately excluded.
# The observation-only Dashboard status forwarder may remain.
#
# The position trajectory controller starts INACTIVE.
# WBC command publication is controlled separately.
#
# The historical runtime remains unchanged.
# ============================================================

#!/usr/bin/env python3
"""
Canonical production-equivalent ASIMOV MuJoCo runtime.

This launcher provides only the mandatory Layer 00 simulation-state path:

    canonical MuJoCo model
        -> ros2_control
        -> /joint_states
        -> pelvis IMU
        -> floating-base ground truth
        -> /clock

Safety policy
-------------
- asimov_integration_position.xml is the only MJCF loaded.
- The diagnostic welded fixture is prohibited.
- position_trajectory_controller is loaded but remains inactive.
- All 23 effort command interfaces remain unclaimed.
- F/T broadcasters are not started.
- No contact state is derived from F/T information.
- No Layer 05-06 estimator or controller is started.

The longer startup delays deliberately place controller configuration after
the observed MuJoCo model, actuator, sensor and hardware initialization phase.
"""

from __future__ import annotations

from pathlib import Path

from launch import LaunchDescription
from launch.actions import TimerAction
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch.substitutions import Command
from launch.substitutions import FindExecutable


def make_controller_spawner(
    controller_name: str,
    parameter_file: Path,
    delay_seconds: float,
    *,
    start_inactive: bool = False,
) -> TimerAction:
    """Create one delayed controller-manager spawner."""

    arguments = [
        controller_name,

        "--controller-manager",
        "/controller_manager",

        "--param-file",
        str(parameter_file),

        "--controller-manager-timeout",
        "60",

        "--service-call-timeout",
        "30",

        "--switch-timeout",
        "30",
    ]

    if start_inactive:
        # Configure the command controller without claiming interfaces.
        arguments.append(
            "--inactive"
        )

    return TimerAction(
        period=delay_seconds,
        actions=[
            Node(
                package="controller_manager",
                executable="spawner",
                output="screen",
                arguments=arguments,
            )
        ],
    )


def generate_launch_description() -> LaunchDescription:
    """Build the canonical MuJoCo runtime graph."""

    package_root = Path(
        __file__
    ).resolve().parents[1]

    control_xacro = (
        package_root
        / "urdf"
        / "asimov_mujoco_control_sensors_position.urdf.xacro"
    )

    canonical_mjcf = (
        package_root
        / "models"
        / "asimo"
        / "xmls"
        / "asimov_integration_position.xml"
    )

    main_controller_yaml = (
        package_root
        / "config"
        / "asimov_mujoco_position_controllers.yaml"
    )

    sensor_controller_types_yaml = (
        package_root
        / "config"
        / "asimov_state_sensor_controller_types.yaml"
    )

    safe_effort_yaml = (
        package_root
        / "config"
        / "layer05_03_position_control/position_trajectory_controller.yaml"
    )

    pelvis_imu_yaml = (
        package_root
        / "config"
        / "pelvis_imu_broadcaster.yaml"
    )

    required_files = (
        control_xacro,
        canonical_mjcf,
        main_controller_yaml,
        sensor_controller_types_yaml,
        safe_effort_yaml,
        pelvis_imu_yaml,
    )

    for required_file in required_files:
        if not required_file.is_file():
            raise FileNotFoundError(
                f"Required canonical runtime file is missing: "
                f"{required_file}"
            )

    robot_description = ParameterValue(
        Command(
            [
                FindExecutable(
                    name="xacro"
                ),
                " ",
                str(control_xacro),

                " mujoco_model:=",
                str(canonical_mjcf),

                # WSL canonical runtime is headless.
                " headless:=true",

                " sim_speed_factor:=-1.0",

                (
                    " odom_topic:="
                    "/simulator/floating_base_state"
                ),
            ]
        ),
        value_type=str,
    )

    description_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        name="mujoco_control_description_publisher",
        output="screen",
        parameters=[
            {
                "robot_description": robot_description,
                "use_sim_time": True,
            }
        ],
    )

    mujoco_control_node = Node(
        package="mujoco_ros2_control",
        executable="ros2_control_node",
        output="screen",
        parameters=[
            str(main_controller_yaml),
            str(sensor_controller_types_yaml),
            {
                "use_sim_time": True,
            },
        ],
        remappings=[
            (
                "~/robot_description",
                "/robot_description",
            )
        ],
    )

    # The previous runtime required approximately eight seconds for MuJoCo
    # hardware activation. A substantial margin is used here.
    joint_state_spawner = make_controller_spawner(
        controller_name="joint_state_broadcaster",
        parameter_file=main_controller_yaml,
        delay_seconds=15.0,
    )

    # This controller must remain inactive and must not claim effort commands.
    position_trajectory_spawner = make_controller_spawner(
        controller_name="position_trajectory_controller",
        parameter_file=safe_effort_yaml,
        delay_seconds=18.0,
        start_inactive=True,
    )

    pelvis_imu_spawner = make_controller_spawner(
        controller_name="pelvis_imu_broadcaster",
        parameter_file=pelvis_imu_yaml,
        delay_seconds=21.0,
    )

    return LaunchDescription(
        [

        Node(
            package='humanoid_dashboard_bridge',
            executable='dashboard_position_action_state_http_forwarder',
            name='dashboard_position_action_state_http_forwarder',
            output='screen',
        ),

            description_publisher,
            mujoco_control_node,
            joint_state_spawner,
            position_trajectory_spawner,
            pelvis_imu_spawner,
        ]
    )
