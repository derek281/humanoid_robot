#!/usr/bin/env python3

"""
Launch the Section 05-06.19 diagnostic fixture runtime.

This launch is intentionally smaller than asimov_mujoco_state_sensors.launch.py.

It starts only:

- the ASIMOV diagnostic fixture MJCF;
- robot_state_publisher for the ros2_control description;
- the MuJoCo ros2_control runtime and controller manager;
- joint_state_broadcaster;
- pelvis_imu_broadcaster.

It does not spawn any effort controller, force-torque broadcaster, contact
publisher, standing controller, or balance controller.

This fixture runtime is diagnostic only. It cannot establish floating-base
standing acceptance.
"""

from pathlib import Path
from typing import Union

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import TimerAction
from launch.substitutions import Command, FindExecutable
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


PathLike = Union[str, Path]

DIAGNOSTIC_FIXTURE_NAME = (
    "section_05_06_16_world_to_floating_base_fixture"
)


def make_delayed_spawner(
    controller_name: str,
    parameter_file: PathLike,
    delay_seconds: float,
) -> TimerAction:
    """
    Create one delayed controller-manager spawner.

    Only state broadcasters are permitted in this launch.
    """

    arguments = [
        controller_name,

        "--controller-manager",
        "/controller_manager",

        "--param-file",
        str(parameter_file),

        "--controller-manager-timeout",
        "60",

        "--service-call-timeout",
        "20",

        "--switch-timeout",
        "20",
    ]

    return TimerAction(
        period=delay_seconds,
        actions=[
            Node(
                package="controller_manager",
                executable="spawner",
                output="screen",
                emulate_tty=True,
                arguments=arguments,
            )
        ],
    )


def generate_launch_description() -> LaunchDescription:
    """Create the isolated MuJoCo fixture runtime."""

    package_root = Path(
        get_package_share_directory(
            "humanoid_mujoco"
        )
    )

    enhanced_control_xacro = (
        package_root
        / "urdf"
        / "asimov_mujoco_control_sensors.urdf.xacro"
    )

    fixture_mjcf = (
        package_root
        / "models"
        / "asimo"
        / "xmls"
        / "asimov_integration_fixture.xml"
    )

    main_controller_yaml = (
        package_root
        / "config"
        / "asimov_mujoco_controllers.yaml"
    )

    sensor_controller_types_yaml = (
        package_root
        / "config"
        / "asimov_state_sensor_controller_types.yaml"
    )

    pelvis_imu_broadcaster_yaml = (
        package_root
        / "config"
        / "pelvis_imu_broadcaster.yaml"
    )

    required_files = (
        enhanced_control_xacro,
        fixture_mjcf,
        main_controller_yaml,
        sensor_controller_types_yaml,
        pelvis_imu_broadcaster_yaml,
    )

    for required_file in required_files:
        if not required_file.is_file():
            raise FileNotFoundError(
                "Required Check 4 runtime file is missing: "
                f"{required_file}"
            )

    fixture_text = fixture_mjcf.read_text(
        encoding="utf-8",
        errors="replace",
    )

    if DIAGNOSTIC_FIXTURE_NAME not in fixture_text:
        raise RuntimeError(
            "The selected MJCF does not contain the exact "
            "Section 05-06.16 diagnostic fixture: "
            f"{fixture_mjcf}"
        )

    # Expand the ros2_control Xacro with the permanently separated
    # diagnostic fixture MJCF.
    robot_description = ParameterValue(
        Command(
            [
                FindExecutable(name="xacro"),
                " ",
                str(enhanced_control_xacro),

                " mujoco_model:=",
                str(fixture_mjcf),

                " headless:=true",
                " sim_speed_factor:=-1.0",

                # Ground truth may be published by the simulator, but no
                # estimator in this diagnostic subscribes to it.
                (
                    " odom_topic:="
                    "/simulator/floating_base_state"
                ),
            ]
        ),
        value_type=str,
    )

    robot_description_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        name="mujoco_control_description_publisher",
        output="screen",
        emulate_tty=True,
        parameters=[
            {
                "robot_description": robot_description,
                "use_sim_time": True,
            }
        ],
    )

    # The MuJoCo-specific executable provides the controller manager and
    # simulation clock. Controller type declarations may exist in the YAML,
    # but only the two broadcasters below are actually spawned.
    mujoco_control_node = Node(
        package="mujoco_ros2_control",
        executable="ros2_control_node",
        output="screen",
        emulate_tty=True,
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

    joint_state_spawner = make_delayed_spawner(
        controller_name="joint_state_broadcaster",
        parameter_file=main_controller_yaml,
        delay_seconds=2.0,
    )

    pelvis_imu_spawner = make_delayed_spawner(
        controller_name="pelvis_imu_broadcaster",
        parameter_file=pelvis_imu_broadcaster_yaml,
        delay_seconds=5.0,
    )

    return LaunchDescription(
        [
            robot_description_publisher,
            mujoco_control_node,
            joint_state_spawner,
            pelvis_imu_spawner,
        ]
    )
