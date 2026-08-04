#!/usr/bin/env python3
"""Launch the complete repaired Layer 03-01 through Layer 03-04 pipeline.

The launch starts nine custom repair nodes plus the standard
robot_state_publisher. It does not start MuJoCo, controller_manager,
broadcasters, or any actuator-command controller.

TF ownership:
- odom -> base_footprint: humanoid_odom_tf_publisher
- base_footprint -> pelvis_link: humanoid_pelvis_tf_publisher
- pelvis_link -> articulated descendants: asimov_robot_state_publisher
"""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import Command, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare
from launch.substitutions import PathJoinSubstitution


def generate_launch_description() -> LaunchDescription:
    """Build the complete repaired Layer 03 launch graph."""

    package_share = Path(
        get_package_share_directory("humanoid_layer03_repair")
    )
    config_file = str(package_share / "config" / "layer03_repair.yaml")

    use_sim_time = LaunchConfiguration("use_sim_time")
    input_profile = LaunchConfiguration("input_profile")
    robot_description_file = LaunchConfiguration(
        "robot_description_file"
    )
    nominal_pelvis_height_m = LaunchConfiguration(
        "nominal_pelvis_height_m"
    )

    default_robot_description = PathJoinSubstitution(
        [
            FindPackageShare("humanoid_description"),
            "urdf",
            "asimov",
            "asimov.urdf.xacro",
        ]
    )

    shared_parameters = [
        config_file,
        {"use_sim_time": use_sim_time},
    ]

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="true",
                description="Use /clock when running with MuJoCo.",
            ),
            DeclareLaunchArgument(
                "input_profile",
                default_value="mujoco",
                description="mujoco, real, or auto_failover.",
            ),
            DeclareLaunchArgument(
                "robot_description_file",
                default_value=default_robot_description,
                description=(
                    "Canonical pelvis-rooted ASIMOV Xacro/URDF file."
                ),
            ),
            DeclareLaunchArgument(
                "nominal_pelvis_height_m",
                default_value="0.596347328087",
                description=(
                    "Temporary pelvis height for orientation-only "
                    "degraded estimation. Recalibrate after model changes."
                ),
            ),
            Node(
                package="humanoid_layer03_repair",
                executable="humanoid_state_aggregator",
                name="humanoid_state_aggregator",
                output="screen",
                parameters=shared_parameters,
            ),
            Node(
                package="humanoid_layer03_repair",
                executable="humanoid_state_input_router",
                name="humanoid_state_input_router",
                output="screen",
                parameters=[
                    config_file,
                    {
                        "use_sim_time": use_sim_time,
                        "input_profile": input_profile,
                    },
                ],
            ),
            Node(
                package="humanoid_layer03_repair",
                executable="humanoid_state_to_joint_state",
                name="humanoid_state_to_joint_state",
                output="screen",
                parameters=shared_parameters,
            ),
            Node(
                package="robot_state_publisher",
                executable="robot_state_publisher",
                name="asimov_robot_state_publisher",
                output="screen",
                parameters=[
                    {
                        "use_sim_time": use_sim_time,
                        "robot_description": Command(
                            ["xacro ", robot_description_file]
                        ),
                        "publish_frequency": 100.0,
                        "ignore_timestamp": False,
                    }
                ],
                remappings=[
                    (
                        "/joint_states",
                        "/humanoid/state/joint_states_validated",
                    )
                ],
            ),
            Node(
                package="humanoid_layer03_repair",
                executable="humanoid_floating_base_estimator",
                name="humanoid_floating_base_estimator",
                output="screen",
                parameters=[
                    config_file,
                    {
                        "use_sim_time": use_sim_time,
                        "nominal_pelvis_height_m": ParameterValue(
                            nominal_pelvis_height_m,
                            value_type=float,
                        ),
                    },
                ],
            ),
            Node(
                package="humanoid_layer03_repair",
                executable="humanoid_odometry_publisher",
                name="humanoid_odometry_publisher",
                output="screen",
                parameters=shared_parameters,
            ),
            Node(
                package="humanoid_layer03_repair",
                executable="humanoid_odom_tf_publisher",
                name="humanoid_odom_tf_publisher",
                output="screen",
                parameters=shared_parameters,
            ),
            Node(
                package="humanoid_layer03_repair",
                executable="humanoid_pelvis_tf_publisher",
                name="humanoid_pelvis_tf_publisher",
                output="screen",
                parameters=shared_parameters,
            ),
            Node(
                package="humanoid_layer03_repair",
                executable="contact_state_builder_node",
                name="contact_state_builder_node",
                output="screen",
                parameters=shared_parameters,
            ),
            Node(
                package="humanoid_layer03_repair",
                executable="humanoid_pipeline_watchdog",
                name="humanoid_pipeline_watchdog",
                output="screen",
                parameters=shared_parameters,
            ),
        ]
    )
