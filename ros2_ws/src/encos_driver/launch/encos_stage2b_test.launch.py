from pathlib import Path

from ament_index_python.packages import (
    get_package_share_directory,
)

from launch import LaunchDescription

from launch_ros.actions import Node


def generate_launch_description():

    share_dir = Path(
        get_package_share_directory(
            "encos_driver"
        )
    )

    urdf_path = (
        share_dir
        / "config"
        / "encos_stage2b_test.urdf"
    )

    controllers_path = (
        share_dir
        / "config"
        / "encos_stage2b_controllers.yaml"
    )

    jtc_params_path = (
        share_dir
        / "config"
        / "encos_stage2b_jtc.yaml"
    )

    robot_description = (
        urdf_path.read_text()
    )

    controller_manager = Node(
        package="controller_manager",
        executable="ros2_control_node",
        namespace="",
        parameters=[
            {
                "robot_description":
                    robot_description,
            },
            str(controllers_path),
        ],
        output="screen",
    )

    joint_state_broadcaster = Node(
        package="controller_manager",
        executable="spawner",
        arguments=[
            "joint_state_broadcaster",
            "--controller-manager",
            "/controller_manager",
        ],
        output="screen",
    )

    position_trajectory_controller = Node(
        package="controller_manager",
        executable="spawner",
        arguments=[
            "position_trajectory_controller",
            "--controller-manager",
            "/controller_manager",
            "--param-file",
            str(jtc_params_path),
        ],
        output="screen",
    )

    return LaunchDescription(
        [
            controller_manager,
            joint_state_broadcaster,
            position_trajectory_controller,
        ]
    )
