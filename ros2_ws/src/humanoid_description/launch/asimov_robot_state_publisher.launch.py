#!/usr/bin/env python3

"""Launch the canonical ASIMOV robot_state_publisher.

TF ownership:
- robot_state_publisher owns the articulated tree below pelvis_link.
- It does not publish map, odom, base_footprint, or floating-base TF.
- Joint input is remapped to the validated 25-joint state topic.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import (
    Command,
    FindExecutable,
    LaunchConfiguration,
    PathJoinSubstitution,
)
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Create the ASIMOV TF-description launch graph."""

    use_sim_time = LaunchConfiguration("use_sim_time")
    publish_frequency = LaunchConfiguration("publish_frequency")
    joint_states_topic = LaunchConfiguration("joint_states_topic")

    xacro_file = PathJoinSubstitution(
        [
            FindPackageShare("humanoid_description"),
            "urdf",
            "asimov",
            "asimov.urdf.xacro",
        ]
    )

    robot_description = ParameterValue(
        Command(
            [
                FindExecutable(name="xacro"),
                " ",
                xacro_file,
            ]
        ),
        value_type=str,
    )

    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        name="asimov_robot_state_publisher",
        output="screen",
        parameters=[
            {
                "robot_description": robot_description,
                "use_sim_time": ParameterValue(
                    use_sim_time,
                    value_type=bool,
                ),
                "publish_frequency": ParameterValue(
                    publish_frequency,
                    value_type=float,
                ),
                "ignore_timestamp": False,
            }
        ],
        remappings=[
            (
                "joint_states",
                joint_states_topic,
            )
        ],
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="false",
                description=(
                    "Use the ROS simulation clock. Set true only "
                    "when a valid /clock publisher is running."
                ),
            ),
            DeclareLaunchArgument(
                "publish_frequency",
                default_value="50.0",
                description=(
                    "Maximum dynamic TF publication frequency."
                ),
            ),
            DeclareLaunchArgument(
                "joint_states_topic",
                default_value=(
                    "/humanoid/state/"
                    "joint_states_validated"
                ),
                description=(
                    "Validated canonical 25-joint JointState topic."
                ),
            ),
            robot_state_publisher,
        ]
    )
