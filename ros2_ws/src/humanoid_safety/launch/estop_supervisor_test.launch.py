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
                default_value="false",
            ),

            DeclareLaunchArgument(
                "state_timeout_sec",
                default_value="1.0",
                description=(
                    "Development/test E-stop receipt "
                    "watchdog. Not production-qualified."
                ),
            ),

            Node(
                package="humanoid_safety",
                executable=(
                    "estop_supervisor_node"
                ),
                name=(
                    "estop_supervisor_test_node"
                ),
                output="screen",
                parameters=[
                    {
                        "use_sim_time":
                            use_sim_time,

                        "estop_state_topic":
                            "/test/estop/state",

                        "estop_status_topic":
                            "/test/estop/status",

                        "state_timeout_sec":
                            state_timeout_sec,
                    }
                ],
            ),

            Node(
                package="humanoid_safety",
                executable=(
                    "fake_estop_hardware_node"
                ),
                name=(
                    "fake_estop_hardware_node"
                ),
                output="screen",
                parameters=[
                    {
                        "use_sim_time":
                            use_sim_time,

                        "estop_state_topic":
                            "/test/estop/state",

                        "scenario":
                            "silent",

                        "publish_period_sec":
                            0.05,
                    }
                ],
            ),
        ]
    )
