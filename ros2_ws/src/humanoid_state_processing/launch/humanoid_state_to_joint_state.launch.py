#!/usr/bin/env python3

"""Launch only the Layer 03-02 validated state adapter."""

from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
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
                "output_topic",
                default_value=(
                    "/humanoid/state/joint_states_validated"
                ),
            ),
            Node(
                package="humanoid_state_processing",
                executable="humanoid_state_to_joint_state",
                name="humanoid_state_to_joint_state",
                output="screen",
                parameters=[
                    {
                        "use_sim_time": ParameterValue(
                            LaunchConfiguration("use_sim_time"),
                            value_type=bool,
                        ),
                        "input_topic": LaunchConfiguration(
                            "input_topic"
                        ),
                        "output_topic": LaunchConfiguration(
                            "output_topic"
                        ),
                        "joint_contract_path": str(contract_path),
                        "expected_frame_id": "pelvis_link",
                        "max_transport_age_sec": 0.150,
                        "max_source_joint_age_sec": 0.100,
                        "max_source_skew_sec": 0.020,
                        "future_tolerance_sec": 0.050,
                        "position_limit_tolerance_rad": 0.005,
                    }
                ],
            ),
        ]
    )
