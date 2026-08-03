#!/usr/bin/env python3

"""Launch the validated ASIMOV HumanoidState-to-TF pipeline.

Pipeline:
  HumanoidState
    -> strict adapter
    -> validated JointState
    -> robot_state_publisher
    -> pelvis-relative articulated TF

This launch does not start the upstream state aggregator or publish the
floating-base transform.
"""

from pathlib import Path

from ament_index_python.packages import (
    get_package_share_directory,
)
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import (
    Command,
    FindExecutable,
    LaunchConfiguration,
)
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    """Create the integrated validated TF launch graph."""

    description_share = Path(
        get_package_share_directory("humanoid_description")
    )

    joint_contract = (
        description_share
        / "config"
        / "asimov_urdf_joint_frame_contract.json"
    )

    xacro_file = (
        description_share
        / "urdf"
        / "asimov"
        / "asimov.urdf.xacro"
    )

    if not joint_contract.is_file():
        raise RuntimeError(
            "Installed joint-frame contract is missing: "
            f"{joint_contract}"
        )

    if not xacro_file.is_file():
        raise RuntimeError(
            "Installed canonical Xacro is missing: "
            f"{xacro_file}"
        )

    use_sim_time = LaunchConfiguration("use_sim_time")
    input_topic = LaunchConfiguration("input_topic")
    validated_joint_states_topic = LaunchConfiguration(
        "validated_joint_states_topic"
    )
    publish_frequency = LaunchConfiguration(
        "publish_frequency"
    )

    robot_description = ParameterValue(
        Command(
            [
                FindExecutable(name="xacro"),
                " ",
                str(xacro_file),
            ]
        ),
        value_type=str,
    )

    adapter = Node(
        package="humanoid_state_processing",
        executable="humanoid_state_to_joint_state",
        name="humanoid_state_to_joint_state",
        output="screen",
        parameters=[
            {
                "use_sim_time": ParameterValue(
                    use_sim_time,
                    value_type=bool,
                ),
                "input_topic": input_topic,
                "output_topic":
                    validated_joint_states_topic,
                "joint_contract_path":
                    str(joint_contract),
                "expected_frame_id": "pelvis_link",
                "max_transport_age_sec": 0.150,
                "max_source_joint_age_sec": 0.100,
                "max_source_skew_sec": 0.020,
                "future_tolerance_sec": 0.050,
                "position_limit_tolerance_rad": 0.005,
            }
        ],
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
                validated_joint_states_topic,
            )
        ],
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="false",
                description=(
                    "Use /clock. Set true only when an active "
                    "simulation clock publisher exists."
                ),
            ),
            DeclareLaunchArgument(
                "input_topic",
                default_value="/humanoid/state/synchronized",
                description=(
                    "Validated synchronized HumanoidState input."
                ),
            ),
            DeclareLaunchArgument(
                "validated_joint_states_topic",
                default_value=(
                    "/humanoid/state/"
                    "joint_states_validated"
                ),
                description=(
                    "Canonical JointState topic consumed only by "
                    "robot_state_publisher."
                ),
            ),
            DeclareLaunchArgument(
                "publish_frequency",
                default_value="50.0",
                description=(
                    "Maximum robot_state_publisher dynamic TF rate."
                ),
            ),
            adapter,
            robot_state_publisher,
        ]
    )
