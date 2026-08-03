from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    package_share = Path(
        get_package_share_directory("humanoid_contact_estimation")
    )

    default_config = (
        package_share
        / "config"
        / "contact_state_builder.yaml"
    )

    config_file = LaunchConfiguration("config_file")
    use_sim_time = LaunchConfiguration("use_sim_time")

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "config_file",
                default_value=str(default_config),
                description=(
                    "Contact-state builder YAML configuration."
                ),
            ),
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="false",
                description="Use ROS simulation time.",
            ),
            Node(
                package="humanoid_contact_estimation",
                executable="contact_state_builder_node",
                name="contact_state_builder_node",
                output="screen",
                parameters=[
                    config_file,
                    {
                        "use_sim_time": use_sim_time,
                    },
                ],
            ),
        ]
    )
