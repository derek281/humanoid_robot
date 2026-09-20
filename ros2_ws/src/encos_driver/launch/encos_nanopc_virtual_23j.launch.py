from pathlib import Path

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import TimerAction

from launch_ros.actions import Node


def generate_launch_description():

    share = Path(
        get_package_share_directory("encos_driver")
    )

    urdf_file = (
        share
        / "config"
        / "encos_nanopc_virtual_23j.urdf"
    )

    controller_file = (
        share
        / "config"
        / "encos_nanopc_virtual_23j_controllers.yaml"
    )

    jtc_file = (
        share
        / "config"
        / "encos_nanopc_virtual_23j_jtc.yaml"
    )

    robot_description = urdf_file.read_text()

    controller_manager = Node(
        package="controller_manager",
        executable="ros2_control_node",
        output="screen",
        parameters=[
            {
                "robot_description": robot_description,
                "use_sim_time": False,
            },
            str(controller_file),
        ],
    )

    joint_state_broadcaster = Node(
        package="controller_manager",
        executable="spawner",
        name="spawner_joint_state_broadcaster",
        output="screen",
        arguments=[
            "joint_state_broadcaster",
            "--controller-manager",
            "/controller_manager",
            "--controller-manager-timeout",
            "30",
        ],
    )

    position_trajectory_controller = Node(
        package="controller_manager",
        executable="spawner",
        name="spawner_position_trajectory_controller",
        output="screen",
        arguments=[
            "position_trajectory_controller",
            "--controller-manager",
            "/controller_manager",
            "--controller-manager-timeout",
            "30",
            "--param-file",
            str(jtc_file),
        ],
    )

    return LaunchDescription([
        controller_manager,

        TimerAction(
            period=3.0,
            actions=[
                joint_state_broadcaster,
            ],
        ),

        TimerAction(
            period=6.0,
            actions=[
                position_trajectory_controller,
            ],
        ),
    ])
