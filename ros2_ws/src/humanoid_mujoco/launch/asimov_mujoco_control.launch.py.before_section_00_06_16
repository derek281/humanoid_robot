#!/usr/bin/env python3

"""Launch ASIMOV MuJoCo with ros2_control.

Started processes
-----------------
1. robot_state_publisher
   Expands and publishes the control-only URDF.

2. mujoco_ros2_control/ros2_control_node
   Runs MuJoCo and the controller-manager loop.

3. joint_state_broadcaster spawner
   Starts state publication.

4. safe_effort_controller spawner
   Loads and configures the direct torque controller but leaves it inactive.

Path handling
-------------
The package root is derived from this launch file's location.

No username, workspace variable, or separately remembered shell path is
required after this file has been created.
"""

from __future__ import annotations

from pathlib import Path

from launch import LaunchDescription
from launch import LaunchService
from launch.actions import TimerAction
from launch.substitutions import Command
from launch.substitutions import FindExecutable
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    """Build the complete MuJoCo control launch description."""

    # This launch file is stored in:
    #
    #   humanoid_mujoco/launch/
    #
    # Therefore, parents[1] is the humanoid_mujoco package root.
    package_root = Path(__file__).resolve().parents[1]

    control_xacro = (
        package_root
        / "urdf"
        / "asimov_mujoco_control.urdf.xacro"
    )

    canonical_mjcf = (
        package_root
        / "models"
        / "asimo"
        / "xmls"
        / "asimov_integration.xml"
    )

    controller_yaml = (
        package_root
        / "config"
        / "asimov_mujoco_controllers.yaml"
    )

    # Controller-instance parameters are kept in a dedicated file.
    # This prevents a process-wide node-name remap or namespace from
    # hiding the required `joints` parameter.
    safe_effort_controller_yaml = (
        package_root
        / "config"
        / "safe_effort_controller.yaml"
    )

    # Stop before launching when one of the required resources is absent.
    for required_path in (
        control_xacro,
        canonical_mjcf,
        controller_yaml,
        safe_effort_controller_yaml,
    ):
        if not required_path.is_file():
            raise FileNotFoundError(required_path)

    # Expand the control Xacro at launch time.
    #
    # The MJCF path is supplied directly to the Xacro argument, so the
    # expanded ros2_control hardware parameters always point to the active
    # canonical model.
    robot_description = ParameterValue(
        Command(
            [
                FindExecutable(name="xacro"),
                " ",
                str(control_xacro),
                " mujoco_model:=",
                str(canonical_mjcf),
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

    # robot_state_publisher owns and publishes /robot_description.
    #
    # This control-only URDF contains only a placeholder root link and the
    # ros2_control definition. It is not the final visualization TF model.
    robot_description_publisher = Node(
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

    # Use the MuJoCo-specific control node installed in Section 00-06.13.
    #
    # The controller manager's private robot-description topic is remapped
    # to the topic published by robot_state_publisher.
    control_node = Node(
        package="mujoco_ros2_control",
        executable="ros2_control_node",
        output="screen",
        parameters=[
            str(controller_yaml),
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

    # Start the Joint State Broadcaster after the controller-manager
    # process has had time to initialize the MuJoCo hardware.
    joint_state_broadcaster_spawner = TimerAction(
        period=2.0,
        actions=[
            Node(
                package="controller_manager",
                executable="spawner",
                output="screen",
                arguments=[
                    "joint_state_broadcaster",
                    "--controller-manager",
                    "/controller_manager",
                    "--param-file",
                    str(controller_yaml),
                    "--controller-manager-timeout",
                    "60",
                    "--service-call-timeout",
                    "20",
                ],
            )
        ],
    )

    # Load and configure the effort controller but do not activate it.
    #
    # This ensures that all command interfaces remain unclaimed until the
    # user has inspected the controller and hardware state.
    safe_effort_controller_spawner = TimerAction(
        period=4.0,
        actions=[
            Node(
                package="controller_manager",
                executable="spawner",
                output="screen",
                arguments=[
                    "safe_effort_controller",
                    "--controller-manager",
                    "/controller_manager",
                    "--param-file",
                    str(safe_effort_controller_yaml),
                    "--inactive",
                    "--controller-manager-timeout",
                    "60",
                    "--service-call-timeout",
                    "20",
                ],
            )
        ],
    )

    return LaunchDescription(
        [
            robot_description_publisher,
            control_node,
            joint_state_broadcaster_spawner,
            safe_effort_controller_spawner,
        ]
    )


def main() -> int:
    """Allow this source-local launch file to run directly with Python."""

    launch_service = LaunchService()

    launch_service.include_launch_description(
        generate_launch_description()
    )

    return launch_service.run()


if __name__ == "__main__":
    raise SystemExit(main())
