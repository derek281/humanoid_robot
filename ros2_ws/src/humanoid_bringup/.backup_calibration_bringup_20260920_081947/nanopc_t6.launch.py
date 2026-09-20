"""NanoPC T6 top-level bringup.

Modes:

    mode:=mujoco
        Runs the KUT Humanoid Robot MuJoCo position-control runtime and the
        NanoPC common state/safety stack.

    mode:=actual
        Runs the NanoPC physical-hardware state/safety stack.
        Physical ENCOS actuation remains explicitly gated.
"""

from __future__ import annotations

import os

from ament_index_python.packages import (
    get_package_share_directory,
)

from launch import LaunchDescription
from launch_ros.actions import Node

from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    LogInfo,
    OpaqueFunction,
)

from launch.conditions import (
    IfCondition,
)

from launch.launch_description_sources import (
    PythonLaunchDescriptionSource,
)

from launch.substitutions import (
    LaunchConfiguration,
    PythonExpression,
)


def include_launch(
    package_name,
    launch_file,
    *,
    condition=None,
    arguments=None,
):

    share = get_package_share_directory(
        package_name
    )

    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                share,
                "launch",
                launch_file,
            )
        ),
        condition=condition,
        launch_arguments=(
            arguments.items()
            if arguments
            else []
        ),
    )


def validate_mode(context):

    mode = (
        LaunchConfiguration(
            "mode"
        )

        .perform(context)
        .strip()
        .lower()
    )

    if mode not in {
        "mujoco",
        "actual",
    }:

        raise RuntimeError(
            "mode must be 'mujoco' or 'actual'; "
            f"received {mode!r}"
        )

    return []


def generate_launch_description():

    mode = LaunchConfiguration(
        "mode"
    )


    enable_compute = LaunchConfiguration(
        "enable_compute"
    )
    enable_actuator_backend = (
        LaunchConfiguration(
            "enable_actuator_backend"
        )
    )

    actuator_launch_package = (
        LaunchConfiguration(
            "actuator_launch_package"
        )
    )

    actuator_launch_file = (
        LaunchConfiguration(
            "actuator_launch_file"
        )
    )


    is_mujoco = IfCondition(
        PythonExpression(
            [
                "'",
                mode,
                "' == 'mujoco'",
            ]
        )
    )


    #
    # IMPORTANT:
    #
    # This is the actual KUT Humanoid Robot MuJoCo simulator runtime.
    # It owns:
    #
    #   mujoco_ros2_control/ros2_control_node
    #   /controller_manager
    #   /joint_states
    #   pelvis_imu_broadcaster
    #   JointTrajectoryController
    #
    mujoco_runtime = include_launch(
        "humanoid_mujoco",
        "asimov_mujoco_position_runtime.launch.py",
        condition=is_mujoco,
    )




    #
    # NanoPC compute telemetry — SINGLE OWNER.
    #
    # This publisher belongs to the NanoPC top-level bringup.
    #
    #   mode:=mujoco
    #       -> development/MuJoCo NanoPC host metrics
    #
    #   mode:=actual
    #       -> physical NanoPC T6 host metrics
    #
    # WinDevPC must only subscribe/cache/display this topic.
    #
    compute_monitor = include_launch(
        "humanoid_compute",
        "nanopc_t6_compute.launch.py",
        condition=IfCondition(
            enable_compute
        ),
        arguments={
            "mode":
                mode,
        },
    )
    #
    # NanoPC compute telemetry — SINGLE OWNER.
    #
    # This publisher belongs to the NanoPC top-level bringup.
    #
    #   mode:=mujoco
    #       -> development/MuJoCo NanoPC host metrics
    #
    #   mode:=actual
    #       -> physical NanoPC T6 host metrics
    #
    # WinDevPC must only subscribe/cache/display this topic.
    #
    #
    # Preserve the existing NanoPC stack.
    #
    # Its old internal interface is:
    #
    #   virtual  -> simulation providers
    #   physical -> hardware providers
    #
    # The new public interface is:
    #
    #   mujoco -> virtual/common simulation profile
    #   actual -> physical profile
    #
    common_hardware_mode = PythonExpression(
        [
            "'virtual' if '",
            mode,
            "' == 'mujoco' "
            "else 'physical'",
        ]
    )


    common_use_sim_time = PythonExpression(
        [
            "'true' if '",
            mode,
            "' == 'mujoco' "
            "else 'false'",
        ]
    )


    #
    # MuJoCo runtime already provides the canonical pelvis IMU
    # through ros2_control.
    #
    # Therefore disable the old virtual IMU fixture when the
    # KUT Humanoid Robot simulator is running.
    #
    common_enable_imu = PythonExpression(
        [
            "'false' if '",
            mode,
            "' == 'mujoco' "
            "else 'true'",
        ]
    )


    common_stack = include_launch(
        "humanoid_bringup",
        "nanopc_t6_common.launch.py",
        arguments={
            "hardware_mode":
                common_hardware_mode,

            "use_sim_time":
                common_use_sim_time,

            "enable_imu":
                common_enable_imu,

            "enable_actuator_backend":
                enable_actuator_backend,

            "actuator_launch_package":
                actuator_launch_package,

            "actuator_launch_file":
                actuator_launch_file,
        },
    )



    # ==========================================================
    # NANOPC MOTION RUNTIME — AUTO MANAGED
    # ==========================================================
    #
    # NanoPC owns the Pose/Action motion-library runtime.
    #
    # Command path:
    #
    # Dashboard / CLI / Futaba
    #          |
    #          v
    # /humanoid/motion/action/start
    #          |
    #          v
    # motion_action_executor
    #          |
    #          v
    # /humanoid/control/follow_joint_trajectory
    #          |
    #          v
    # position_trajectory_safety_gate_node
    #          |
    #          v
    # position_trajectory_controller
    #
    # IMPORTANT:
    # motion_action_executor must NOT connect directly to the
    # internal JTC FollowJointTrajectory action.
    #
    motion_library_server = Node(
        package="humanoid_motion_library",
        executable="motion_library_server",
        name="motion_library_server",
        output="screen",
        parameters=[
            {
                "database_path":
                    "/home/member1/robot_project/"
                    "humanoid_robot/data/"
                    "motion_library.db",
            },
        ],
    )

    motion_action_executor = Node(
        package="humanoid_motion_library",
        executable="motion_action_executor",
        name="motion_action_executor",
        output="screen",
        parameters=[
            {
                "database_path":
                    "/home/member1/robot_project/"
                    "humanoid_robot/data/"
                    "motion_library.db",

                "public_action":
                    "/humanoid/control/"
                    "follow_joint_trajectory",
            },
        ],
    )

    return LaunchDescription(
        [

            DeclareLaunchArgument(
                "mode",
                default_value="mujoco",
                choices=[
                    "mujoco",
                    "actual",
                ],
                description=(
                    "NanoPC T6 mode: mujoco or actual."
                ),
            ),

            DeclareLaunchArgument(
                "enable_compute",
                default_value="true",
                description=(
                    "Start NanoPC compute telemetry from the "
                    "NanoPC top-level bringup."
                ),
            ),

            DeclareLaunchArgument(
                "enable_actuator_backend",
                default_value="false",
                description=(
                    "Enable physical ENCOS ros2_control "
                    "backend. Keep false until physical "
                    "qualification."
                ),
            ),

            DeclareLaunchArgument(
                "actuator_launch_package",
                default_value="",
            ),

            DeclareLaunchArgument(
                "actuator_launch_file",
                default_value="",
            ),

            OpaqueFunction(
                function=validate_mode
            ),

            LogInfo(
                msg=[
                    "[NanoPC T6] mode=",
                    mode,
                ]
            ),

            LogInfo(
                condition=is_mujoco,
                msg=(
                    "[NanoPC T6] Starting ASIMOV "
                    "MuJoCo position runtime"
                ),
            ),

            #
            # Start simulator first.
            #
            mujoco_runtime,


            compute_monitor,
            #
            # Then NanoPC state/safety consumers.
            #
            common_stack,
            motion_library_server,
        motion_action_executor,
    ]
    )
