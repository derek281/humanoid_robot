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
        / "encos_full23_vcan_test.urdf"
    )

    controllers = (
        share
        / "config"
        / "encos_full23_vcan_controllers.yaml"
    )

    jtc = (
        share
        / "config"
        / "encos_full23_vcan_jtc.yaml"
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
            str(controllers),
        ],
    )

    jsb = Node(
        package="controller_manager",
        executable="spawner",
        output="screen",
        arguments=[
            "joint_state_broadcaster",
            "--controller-manager",
            "/controller_manager",
            "--controller-manager-timeout",
            "30",
        ],
    )

    jtc_node = Node(
        package="controller_manager",
        executable="spawner",
        output="screen",
        arguments=[
            "position_trajectory_controller",
            "--controller-manager",
            "/controller_manager",
            "--controller-manager-timeout",
            "30",
            "--param-file",
            str(jtc),
        ],
    )

    return LaunchDescription([
        controller_manager,

        TimerAction(
            period=3.0,
            actions=[jsb],
        ),

        TimerAction(
            period=6.0,
            actions=[jtc_node],
        ),
    ])
