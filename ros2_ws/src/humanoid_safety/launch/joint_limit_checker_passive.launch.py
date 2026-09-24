from pathlib import Path

from ament_index_python.packages import (
    get_package_share_directory,
)
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    use_sim_time = LaunchConfiguration("use_sim_time")

    package_share = Path(
        get_package_share_directory(
            "humanoid_safety"
        )
    )

    parameter_file = (
        package_share
        / "config"
        / "joint_limit_checker.yaml"
    )

    use_sim_time = LaunchConfiguration(
        "use_sim_time"
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="false",
                description=(
                    "Use the ROS simulation clock."
                ),
            ),

            Node(
                package="humanoid_safety",
                executable=(
                    "joint_limit_checker_node"
                ),
                name="joint_limit_checker_node",
                output="screen",
                parameters=[
                    str(parameter_file),
                    {
                        "use_sim_time":
                            use_sim_time
                    },
                ],
            ),
        ]
    )
