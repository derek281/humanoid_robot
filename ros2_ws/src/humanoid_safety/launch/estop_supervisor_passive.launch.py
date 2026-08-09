from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    use_sim_time = LaunchConfiguration(
        "use_sim_time"
    )
    state_timeout_sec = LaunchConfiguration(
        "state_timeout_sec"
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="true",
            ),
            DeclareLaunchArgument(
                "state_timeout_sec",
                default_value="1.0",
                description=(
                    "Development/test receipt watchdog only; "
                    "not a production-qualified E-stop timeout."
                ),
            ),
            Node(
                package="humanoid_safety",
                executable="estop_supervisor_node",
                name="estop_supervisor_node",
                output="screen",
                parameters=[
                    {
                        "use_sim_time":
                            use_sim_time,
                        "state_timeout_sec":
                            state_timeout_sec,
                    }
                ],
            ),
        ]
    )
