"""Launch the Layer 03-01 humanoid state aggregator.

The production launch file starts exactly one ROS 2 node:

    /humanoid_state_aggregator

It passes the installed state_aggregator.yaml file through the ROS parameter
system. The node constructor independently validates those runtime parameters
against the installed Layer 03-01 architectural contract.

This launch file performs no topic remapping, controller startup, state
estimation, contact processing, balance control, or actuator command.
"""

from pathlib import Path

from ament_index_python.packages import (
    get_package_share_directory,
)
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


PACKAGE_NAME = "humanoid_state_processing"
EXECUTABLE_NAME = "humanoid_state_aggregator"
NODE_NAME = "humanoid_state_aggregator"
CONFIG_RELATIVE_PATH = Path("config/state_aggregator.yaml")


def installed_runtime_config_path() -> Path:
    """Return the installed production parameter-file path.

    Raising a clear error here prevents the launch process from starting with
    a missing or unresolved configuration file.
    """

    package_share = Path(
        get_package_share_directory(PACKAGE_NAME)
    )

    config_path = package_share / CONFIG_RELATIVE_PATH

    if not config_path.is_file():
        raise RuntimeError(
            "Installed aggregator configuration is missing: "
            f"{config_path}"
        )

    return config_path


def generate_launch_description() -> LaunchDescription:
    use_sim_time = LaunchConfiguration("use_sim_time")

    """Create the production Layer 03-01 launch description."""

    default_config_file = str(
        installed_runtime_config_path()
    )

    config_file = LaunchConfiguration("config_file")
    log_level = LaunchConfiguration("log_level")

    declare_config_file = DeclareLaunchArgument(
        "config_file",
        default_value=default_config_file,
        description=(
            "Installed Layer 03-01 aggregator parameter file. "
            "Values must match the validated architectural contract."
        ),
    )

    declare_log_level = DeclareLaunchArgument(
        "log_level",
        default_value="info",
        description=(
            "ROS log level for humanoid_state_aggregator"
        ),
    )

    aggregator_node = Node(
        package=PACKAGE_NAME,
        executable=EXECUTABLE_NAME,
        name=NODE_NAME,
        namespace="/",
        output="screen",
        emulate_tty=True,
        parameters=[
            config_file,
            {
                "use_sim_time": use_sim_time,
            },
        ],
        arguments=[
            "--ros-args",
            "--log-level",
            log_level,
        ],
        respawn=False,
    )

    return LaunchDescription(
        [
            
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="false",
                description="Use ROS simulation time.",
            ),
declare_config_file,
            declare_log_level,
            aggregator_node,
        ]
    )


__all__ = [
    "CONFIG_RELATIVE_PATH",
    "EXECUTABLE_NAME",
    "NODE_NAME",
    "PACKAGE_NAME",
    "generate_launch_description",
    "installed_runtime_config_path",
]
