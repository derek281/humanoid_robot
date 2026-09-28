from pathlib import Path

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription

from launch.actions import (
    DeclareLaunchArgument,
    OpaqueFunction,
    TimerAction,
)

from launch.substitutions import LaunchConfiguration

from launch_ros.actions import Node


def _runtime(context):

    can0_interface = (
        LaunchConfiguration("can0_interface")
        .perform(context)
        .strip()
    )

    can1_interface = (
        LaunchConfiguration("can1_interface")
        .perform(context)
        .strip()
    )

    allowed = {
        ("vcan0", "vcan1"),
        ("can0", "can1"),
    }

    pair = (
        can0_interface,
        can1_interface,
    )

    if pair not in allowed:
        raise RuntimeError(
            "ENCOS NanoPC transport must be "
            "vcan0/vcan1 or can0/can1; "
            f"received {pair!r}"
        )

    share = Path(
        get_package_share_directory(
            "encos_driver"
        )
    )

    urdf_template = (
        share
        / "config"
        / "encos_nanopc_full23.urdf"
    )

    controllers = (
        share
        / "config"
        / "encos_nanopc_full23_controllers.yaml"
    )

    jtc = (
        share
        / "config"
        / "encos_nanopc_full23_jtc.yaml"
    )

    robot_description = (
        urdf_template
        .read_text()
        .replace(
            "CAN0_INTERFACE",
            can0_interface,
        )
        .replace(
            "CAN1_INTERFACE",
            can1_interface,
        )
    )

    controller_manager = Node(
        package="controller_manager",
        executable="ros2_control_node",
        output="screen",
        parameters=[
            {
                "robot_description":
                    robot_description,

                "use_sim_time":
                    False,
            },
            str(controllers),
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

    position_controller = Node(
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
            str(jtc),
        ],
    )

    return [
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
                position_controller,
            ],
        ),
    ]


def generate_launch_description():

    return LaunchDescription([
        DeclareLaunchArgument(
            "can0_interface",
            default_value="vcan0",
        ),

        DeclareLaunchArgument(
            "can1_interface",
            default_value="vcan1",
        ),

        OpaqueFunction(
            function=_runtime
        ),
    ])
