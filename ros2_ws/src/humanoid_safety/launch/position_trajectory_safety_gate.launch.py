from launch import LaunchDescription

from launch.actions import (
    DeclareLaunchArgument,
)

from launch.substitutions import (
    LaunchConfiguration,
)

from launch_ros.actions import Node


def generate_launch_description():

    safety_profile = LaunchConfiguration(
        "safety_profile"
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "safety_profile",
                default_value="simulation",
                choices=[
                    "simulation",
                    "production",
                ],
                description=(
                    "Position trajectory safety profile."
                ),
            ),

            Node(
                package="humanoid_safety",
                executable=(
                    "position_trajectory_safety_gate_node"
                ),
                name=(
                    "position_trajectory_safety_gate_node"
                ),
                output="screen",
                parameters=[
                    {
                        "safety_profile":
                            safety_profile,
                    }
                ],
            ),
        ]
    )
