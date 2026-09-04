from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    # Allow the launch file to use simulation time when running under simulation.
    use_sim_time = LaunchConfiguration(
        "use_sim_time"
    )

    safety_profile = LaunchConfiguration(
        "safety_profile"
    )

    return LaunchDescription(
        [
            # Expose a launch argument so the node can run with either wall time or
            # simulation time depending on the execution environment.
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="true",
            ),
            DeclareLaunchArgument(
                "safety_profile",
                default_value="production",
                description=(
                    "Effort-limit safety qualification profile: "
                    "production or simulation."
                ),
            ),
            # Start the passive effort-limit checker as a ROS 2 node.
            Node(
                package="humanoid_safety",
                executable=(
                    "effort_limit_checker_node"
                ),
                name=(
                    "effort_limit_checker_node"
                ),
                output="screen",
                parameters=[
                    {
                        # Pass the launch argument into the node so it uses the
                        # requested clock source.
                        "use_sim_time":
                            use_sim_time,
                        "safety_profile": safety_profile,
                    }
                ],
            ),
        ]
    )
