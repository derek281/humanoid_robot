"""Launch Humanoid Layer 05-05.12 computation-only WBC validation."""

from launch import LaunchDescription
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare
from launch.substitutions import PathJoinSubstitution


def generate_launch_description():
    config_file = PathJoinSubstitution(
        [
            FindPackageShare(
                "humanoid_control"
            ),
            "config",
            "humanoid_v1_wbc_mujoco_standing_validation.yaml",
        ]
    )

    return LaunchDescription(
        [
            Node(
                package="humanoid_control",
                executable=(
                    "wbc_mujoco_standing_validation_node"
                ),
                name=(
                    "wbc_mujoco_standing_validation_node"
                ),
                output="screen",
                parameters=[
                    config_file,
                ],
            ),
        ]
    )
