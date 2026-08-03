"""Profile-selectable full ASIMOV state and TF pipeline."""

from pathlib import Path

from ament_index_python.packages import (
    get_package_share_directory,
)
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    LogInfo,
)
from launch.launch_description_sources import (
    PythonLaunchDescriptionSource,
)
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import (
    ParameterValue,
)


def generate_launch_description() -> LaunchDescription:
    """Create the profile-selectable full state pipeline."""

    package_share = Path(
        get_package_share_directory(
            "humanoid_state_estimation"
        )
    )

    existing_pipeline_launch = (
        package_share
        / "launch"
        / "asimov_full_tf_with_watchdog.launch.py"
    )

    input_profile = LaunchConfiguration(
        "input_profile"
    )

    use_sim_time = LaunchConfiguration(
        "use_sim_time"
    )

    router = Node(
        package="humanoid_state_estimation",
        executable="humanoid_state_input_router",
        name="humanoid_state_input_router",
        output="screen",
        emulate_tty=True,
        parameters=[
            {
                "use_sim_time":
                    ParameterValue(
                        use_sim_time,
                        value_type=bool,
                    ),

                "input_profile":
                    input_profile,

                "mujoco_input_topic":
                    LaunchConfiguration(
                        "mujoco_input_topic"
                    ),

                "real_input_topic":
                    LaunchConfiguration(
                        "real_input_topic"
                    ),

                "canonical_output_topic":
                    LaunchConfiguration(
                        "canonical_output_topic"
                    ),

                "status_topic":
                    LaunchConfiguration(
                        "router_status_topic"
                    ),

                "mujoco_timeout_sec":
                    ParameterValue(
                        LaunchConfiguration(
                            "mujoco_timeout_sec"
                        ),
                        value_type=float,
                    ),

                "real_timeout_sec":
                    ParameterValue(
                        LaunchConfiguration(
                            "real_timeout_sec"
                        ),
                        value_type=float,
                    ),

                "failback_stable_sec":
                    ParameterValue(
                        LaunchConfiguration(
                            "failback_stable_sec"
                        ),
                        value_type=float,
                    ),

                "minimum_switch_interval_sec":
                    ParameterValue(
                        LaunchConfiguration(
                            "minimum_switch_interval_sec"
                        ),
                        value_type=float,
                    ),

                "check_period_sec":
                    ParameterValue(
                        LaunchConfiguration(
                            "router_check_period_sec"
                        ),
                        value_type=float,
                    ),
            }
        ],
    )

    existing_pipeline = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            str(
                existing_pipeline_launch
            )
        ),
        launch_arguments={
            "use_sim_time":
                use_sim_time,

            "publish_frequency":
                LaunchConfiguration(
                    "publish_frequency"
                ),

            "source_timeout_sec":
                LaunchConfiguration(
                    "source_timeout_sec"
                ),

            "output_timeout_sec":
                LaunchConfiguration(
                    "output_timeout_sec"
                ),

            "recovery_check_count":
                LaunchConfiguration(
                    "recovery_check_count"
                ),
        }.items(),
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            "input_profile",
            default_value="real",
            description=(
                "Input profile: mujoco, real, "
                "or auto_failover."
            ),
        ),

        DeclareLaunchArgument(
            "mujoco_input_topic",
            default_value=(
                "/humanoid/state/"
                "synchronized/mujoco"
            ),
        ),

        DeclareLaunchArgument(
            "real_input_topic",
            default_value=(
                "/humanoid/state/"
                "synchronized/real"
            ),
        ),

        DeclareLaunchArgument(
            "canonical_output_topic",
            default_value=(
                "/humanoid/state/synchronized"
            ),
        ),

        DeclareLaunchArgument(
            "router_status_topic",
            default_value=(
                "/humanoid/state/"
                "input_router_status"
            ),
        ),

        DeclareLaunchArgument(
            "mujoco_timeout_sec",
            default_value="0.350",
        ),

        DeclareLaunchArgument(
            "real_timeout_sec",
            default_value="0.350",
        ),

        DeclareLaunchArgument(
            "failback_stable_sec",
            default_value="1.000",
        ),

        DeclareLaunchArgument(
            "minimum_switch_interval_sec",
            default_value="0.500",
        ),

        DeclareLaunchArgument(
            "router_check_period_sec",
            default_value="0.050",
        ),

        DeclareLaunchArgument(
            "use_sim_time",
            default_value="false",
        ),

        DeclareLaunchArgument(
            "publish_frequency",
            default_value="50.0",
        ),

        DeclareLaunchArgument(
            "source_timeout_sec",
            default_value="0.350",
        ),

        DeclareLaunchArgument(
            "output_timeout_sec",
            default_value="0.350",
        ),

        DeclareLaunchArgument(
            "recovery_check_count",
            default_value="10",
        ),

        LogInfo(
            msg=[
                "L03-03.49: starting profiled "
                "state pipeline; input_profile=",
                input_profile,
            ]
        ),

        router,
        existing_pipeline,
    ])
