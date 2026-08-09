from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    use_sim_time = LaunchConfiguration("use_sim_time")
    scenario = LaunchConfiguration("scenario")
    target_source = LaunchConfiguration("target_source")
    baseline_temperature_c = LaunchConfiguration(
        "baseline_temperature_c"
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="false",
            ),
            DeclareLaunchArgument(
                "scenario",
                default_value="normal",
            ),
            DeclareLaunchArgument(
                "target_source",
                default_value="left_elbow_joint",
            ),
            DeclareLaunchArgument(
                "baseline_temperature_c",
                default_value="35.0",
            ),
            Node(
                package="humanoid_safety",
                executable="fake_thermal_sensor_node",
                name="fake_thermal_sensor_node",
                output="screen",
                parameters=[
                    {
                        "use_sim_time": use_sim_time,
                        "scenario": scenario,
                        "target_source": target_source,
                        "baseline_temperature_c":
                            baseline_temperature_c,
                    }
                ],
            ),
        ]
    )
