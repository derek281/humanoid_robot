#!/usr/bin/env python3

"""Launch the accepted Layer 03-02 validated state-to-TF pipeline."""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import Command, FindExecutable, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    description_share = Path(
        get_package_share_directory("humanoid_description")
    )
    contract_path = (
        description_share
        / "config"
        / "asimov_urdf_joint_frame_contract.json"
    )
    xacro_path = (
        description_share
        / "urdf"
        / "asimov"
        / "asimov.urdf.xacro"
    )

    use_sim_time = LaunchConfiguration("use_sim_time")
    input_topic = LaunchConfiguration("input_topic")
    validated_topic = LaunchConfiguration(
        "validated_joint_states_topic"
    )

    robot_description = ParameterValue(
        Command(
            [
                FindExecutable(name="xacro"),
                " ",
                str(xacro_path),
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
                "output_topic": validated_topic,
                "joint_contract_path": str(contract_path),
                "expected_frame_id": "pelvis_link",
                "max_transport_age_sec": 0.150,
                "max_source_joint_age_sec": 0.100,
                "max_source_skew_sec": 0.020,
                "future_tolerance_sec": 0.050,
                "position_limit_tolerance_rad": 0.005,
            }
        ],
    )

    rsp = Node(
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
                    LaunchConfiguration("publish_frequency"),
                    value_type=float,
                ),
                "ignore_timestamp": False,
            }
        ],
        remappings=[
            ("joint_states", validated_topic),
            (
                "robot_description",
                "/humanoid/description/articulated",
            ),
        ],
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="false",
            ),
            DeclareLaunchArgument(
                "input_topic",
                default_value="/humanoid/state/synchronized",
            ),
            DeclareLaunchArgument(
                "validated_joint_states_topic",
                default_value=(
                    "/humanoid/state/joint_states_validated"
                ),
            ),
            DeclareLaunchArgument(
                "publish_frequency",
                default_value="50.0",
            ),
            adapter,
            rsp,
        ]
    )
