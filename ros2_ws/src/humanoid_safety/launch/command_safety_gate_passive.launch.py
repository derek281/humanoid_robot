from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    package_share = Path(
        get_package_share_directory("humanoid_safety")
    )

    config_file = (
        package_share
        / "config"
        / "command_safety_gate.yaml"
    )

    use_sim_time = LaunchConfiguration("use_sim_time")

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="true",
                description="Use the ROS simulation clock.",
            ),
            Node(
                package="humanoid_safety",
                executable="command_safety_gate_node",
                name="command_safety_gate_node",
                output="screen",
                parameters=[
                    str(config_file),
                    {
                        "use_sim_time": use_sim_time,
                    },
                ],
            ),
        ]
    )
