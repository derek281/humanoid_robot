#!/usr/bin/env python3

from pathlib import Path

from ament_index_python.packages import (
    get_package_share_directory,
)
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    description_share = Path(
        get_package_share_directory("humanoid_description")
    )

    joint_contract = (
        description_share
        / "config"
        / "asimov_urdf_joint_frame_contract.json"
    )

    return LaunchDescription(
        [
            Node(
                package="humanoid_state_processing",
                executable="humanoid_state_to_joint_state",
                name="humanoid_state_to_joint_state",
                output="screen",
                parameters=[
                    {
                        "input_topic":
                            "/humanoid/state/synchronized",
                        "output_topic":
                            "/humanoid/state/"
                            "joint_states_validated",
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
        ]
    )
