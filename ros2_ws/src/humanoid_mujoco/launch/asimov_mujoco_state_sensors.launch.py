#!/usr/bin/env python3

"""Launch ASIMOV MuJoCo with joint and sensor-state publication.

Purpose
-------
This launch file extends the already validated Section 00-06.15 runtime with:

- pelvis IMU publication;
- left-foot force-torque publication;
- right-foot force-torque publication;
- derived foot-contact publication.

The known-good joint-only launch file remains unchanged.

Runtime processes
-----------------
1. robot_state_publisher

   Publishes the enhanced ros2_control description through:

       /robot_description

2. mujoco_ros2_control/ros2_control_node

   Runs:
   - MuJoCo physics;
   - the controller manager;
   - the 500 Hz read-update-write loop;
   - /clock;
   - MuJoCo state topics;
   - simulator services.

3. joint_state_broadcaster

   Publishes:
   - /joint_states
   - /dynamic_joint_states

4. safe_effort_controller

   Loads and configures but remains inactive.
   It must not claim the 23 effort interfaces in this section.

5. pelvis_imu_broadcaster

   Publishes:
   - /pelvis_imu_broadcaster/imu

6. left_foot_ft_broadcaster

   Publishes:
   - /left_foot_ft_broadcaster/wrench

7. right_foot_ft_broadcaster

   Publishes:
   - /right_foot_ft_broadcaster/wrench

8. foot_contact_state_publisher.py

   Subscribes to both wrench topics and publishes:
   - /left_foot/force_z
   - /right_foot/force_z
   - /left_foot/contact
   - /right_foot/contact
   - /foot_contact_state

Path policy
-----------
All project paths are derived from this launch file's location.

The user does not need to define shell path variables before running it.
"""

from __future__ import annotations

from pathlib import Path

from launch import LaunchDescription
from launch import LaunchService
from launch.actions import ExecuteProcess
from launch.actions import TimerAction
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch.substitutions import Command
from launch.substitutions import FindExecutable


def make_controller_spawner(
    controller_name: str,
    parameter_file: Path,
    delay_seconds: float,
    start_inactive: bool = False,
) -> TimerAction:
    """Create one delayed controller spawner.

    Why a delay is used
    -------------------
    MuJoCo needs several seconds to:

    1. load mesh assets;
    2. compile the MJCF;
    3. register actuators;
    4. register sensors;
    5. activate the hardware component;
    6. create controller-manager services.

    Starting every spawner immediately would create unnecessary service
    waiting and make the startup log difficult to understand.

    Why --param-file is used
    ------------------------
    Each controller receives its own parameter file before configuration.
    This prevents the missing-parameter failure that previously left
    safe_effort_controller in the unconfigured state.

    Why the safe controller starts inactive
    ---------------------------------------
    An inactive command controller does not claim the 23 effort command
    interfaces and cannot send torque to the simulated robot.
    """

    spawner_arguments = [
        controller_name,

        # Explicit controller-manager node.
        "--controller-manager",
        "/controller_manager",

        # Load parameters into the controller node before configuring it.
        "--param-file",
        str(parameter_file),

        # Wait up to 60 seconds for controller-manager services.
        "--controller-manager-timeout",
        "60",

        # Wait up to 20 seconds for each individual service response.
        "--service-call-timeout",
        "20",

        # Allow extra time for a lifecycle transition while MuJoCo is busy.
        "--switch-timeout",
        "20",
    ]

    if start_inactive:
        # Load and configure the controller, but do not activate it.
        spawner_arguments.append("--inactive")

    return TimerAction(
        period=delay_seconds,
        actions=[
            Node(
                package="controller_manager",
                executable="spawner",
                output="screen",
                arguments=spawner_arguments,
            )
        ],
    )


def generate_launch_description() -> LaunchDescription:
    """Construct the complete sensor-enabled launch graph."""

    # This launch file is stored under:
    #
    #   humanoid_mujoco/launch/
    #
    # parents[1] therefore resolves to the humanoid_mujoco package root.
    package_root = Path(__file__).resolve().parents[1]

    # ----------------------------------------------------------------
    # Required robot-description resources
    # ----------------------------------------------------------------

    enhanced_control_xacro = (
        package_root
        / "urdf"
        / "asimov_mujoco_control_sensors.urdf.xacro"
    )

    canonical_mjcf = (
        package_root
        / "models"
        / "asimo"
        / "xmls"
        / "asimov_integration.xml"
    )

    # ----------------------------------------------------------------
    # Required controller configuration files
    # ----------------------------------------------------------------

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

    safe_effort_controller_yaml = (
        package_root
        / "config"
        / "safe_effort_controller.yaml"
    )

    pelvis_imu_broadcaster_yaml = (
        package_root
        / "config"
        / "pelvis_imu_broadcaster.yaml"
    )

    left_foot_ft_broadcaster_yaml = (
        package_root
        / "config"
        / "left_foot_ft_broadcaster.yaml"
    )

    right_foot_ft_broadcaster_yaml = (
        package_root
        / "config"
        / "right_foot_ft_broadcaster.yaml"
    )

    # ----------------------------------------------------------------
    # Required source-local ROS node
    # ----------------------------------------------------------------

    foot_contact_node = (
        package_root
        / "tools"
        / "foot_contact_state_publisher.py"
    )

    # ----------------------------------------------------------------
    # Fail launch construction early when a required resource is absent.
    #
    # This produces a precise missing-file error before MuJoCo starts.
    # It does not modify or delete any project resource.
    # ----------------------------------------------------------------

    required_files = [
        enhanced_control_xacro,
        canonical_mjcf,
        main_controller_yaml,
        sensor_controller_types_yaml,
        safe_effort_controller_yaml,
        pelvis_imu_broadcaster_yaml,
        left_foot_ft_broadcaster_yaml,
        right_foot_ft_broadcaster_yaml,
        foot_contact_node,
    ]

    for required_file in required_files:
        if not required_file.is_file():
            raise FileNotFoundError(
                f"Required runtime file is missing: {required_file}"
            )

    # ----------------------------------------------------------------
    # Expand the enhanced Xacro at launch time.
    #
    # The MJCF path is supplied explicitly so the preserved source model
    # asimov.xml cannot be loaded accidentally.
    # ----------------------------------------------------------------

    robot_description = ParameterValue(
        Command(
            [
                FindExecutable(name="xacro"),
                " ",
                str(enhanced_control_xacro),

                " mujoco_model:=",
                str(canonical_mjcf),

                # Do not request a GUI window under WSL.
                " headless:=true",

                # Use the simulator's normal speed-selection behavior.
                " sim_speed_factor:=-1.0",

                # Publish floating-base ground truth on this ROS topic.
                (
                    " odom_topic:="
                    "/simulator/floating_base_state"
                ),
            ]
        ),
        value_type=str,
    )

    # ----------------------------------------------------------------
    # Publish the control-resource description.
    #
    # This is not the final visualization URDF. The canonical MJCF remains
    # authoritative for mass, inertia, contacts, collision and dynamics.
    # ----------------------------------------------------------------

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
    remappings=[
        (
            "/joint_states",
            "/mujoco_control_description/joint_states_unused",
        ),
        (
            "/tf",
            "/mujoco_control_description/tf",
        ),
        (
            "/tf_static",
            "/mujoco_control_description/tf_static",
        ),
    ],
)

    # ----------------------------------------------------------------
    # Start the MuJoCo-specific ros2_control node.
    #
    # The standard controller_manager executable is not used because the
    # MuJoCo integration supplies a modified compatible executable.
    #
    # Do not set a process-wide node name here. Section 00-06.15 proved that
    # a global node-name remap can rename internal nodes and break parameter
    # matching.
    # ----------------------------------------------------------------

    mujoco_control_node = Node(
        package="mujoco_ros2_control",
        executable="ros2_control_node",
        output="screen",
        parameters=[
            # Contains:
            # - controller-manager update rate;
            # - joint_state_broadcaster type;
            # - safe_effort_controller type.
            str(main_controller_yaml),

            # Contains:
            # - pelvis_imu_broadcaster type;
            # - left_foot_ft_broadcaster type;
            # - right_foot_ft_broadcaster type.
            str(sensor_controller_types_yaml),

            # All ROS nodes in this runtime use MuJoCo simulation time.
            {
                "use_sim_time": True,
            },
        ],
        remappings=[
            # Controller manager subscribes to its private
            # ~/robot_description topic. Remap it to the topic published by
            # robot_state_publisher.
            (
                "~/robot_description",
                "/robot_description",
            )
        ],
    )

    # ----------------------------------------------------------------
    # Controller startup order
    # ----------------------------------------------------------------

    joint_state_spawner = make_controller_spawner(
        controller_name="joint_state_broadcaster",
        parameter_file=main_controller_yaml,
        delay_seconds=2.0,
    )

    safe_effort_spawner = make_controller_spawner(
        controller_name="safe_effort_controller",
        parameter_file=safe_effort_controller_yaml,
        delay_seconds=4.0,
        start_inactive=True,
    )

    pelvis_imu_spawner = make_controller_spawner(
        controller_name="pelvis_imu_broadcaster",
        parameter_file=pelvis_imu_broadcaster_yaml,
        delay_seconds=6.0,
    )

    left_foot_ft_spawner = make_controller_spawner(
        controller_name="left_foot_ft_broadcaster",
        parameter_file=left_foot_ft_broadcaster_yaml,
        delay_seconds=7.0,
    )

    right_foot_ft_spawner = make_controller_spawner(
        controller_name="right_foot_ft_broadcaster",
        parameter_file=right_foot_ft_broadcaster_yaml,
        delay_seconds=8.0,
    )

    # ----------------------------------------------------------------
    # Derived contact-state process
    #
    # /usr/bin/python3 is used intentionally because it contains the
    # system ROS 2 Humble rclpy installation.
    #
    # This process may start before wrench messages arrive. ROS 2 will
    # connect the subscriptions automatically when both broadcasters exist.
    # ----------------------------------------------------------------

    foot_contact_process = TimerAction(
        period=10.0,
        actions=[
            ExecuteProcess(
                cmd=[
                    "/usr/bin/python3",
                    str(foot_contact_node),

                    "--ros-args",

                    # Use the /clock topic published by MuJoCo.
                    "-p",
                    "use_sim_time:=true",

                    # Provisional normal-force magnitude threshold.
                    #
                    # This is only for interface validation. It will later
                    # be tuned for robot mass and walking impacts.
                    "-p",
                    "contact_threshold_n:=20.0",
                ],
                output="screen",
            )
        ],
    )

    return LaunchDescription(
        [
            robot_description_publisher,
            mujoco_control_node,
            joint_state_spawner,
            safe_effort_spawner,
            pelvis_imu_spawner,
            left_foot_ft_spawner,
            right_foot_ft_spawner,
            foot_contact_process,
        ]
    )


def main() -> None:
    """Run the source-local launch description."""

    launch_service = LaunchService()

    launch_service.include_launch_description(
        generate_launch_description()
    )

    launch_service.run()


if __name__ == "__main__":
    main()
