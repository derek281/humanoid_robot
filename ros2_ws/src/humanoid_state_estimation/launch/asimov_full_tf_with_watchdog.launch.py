"""Launch the full ASIMOV TF pipeline with freshness supervision."""

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    LogInfo,
)
from launch.launch_description_sources import (
    PythonLaunchDescriptionSource,
)
from launch.substitutions import (
    LaunchConfiguration,
    PathJoinSubstitution,
)
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Create the supervised full-TF pipeline."""

    use_sim_time = LaunchConfiguration(
        "use_sim_time"
    )

    publish_frequency = LaunchConfiguration(
        "publish_frequency"
    )

    source_timeout_sec = LaunchConfiguration(
        "source_timeout_sec"
    )

    output_timeout_sec = LaunchConfiguration(
        "output_timeout_sec"
    )

    recovery_check_count = LaunchConfiguration(
        "recovery_check_count"
    )

    full_pipeline = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution(
                [
                    FindPackageShare(
                        "humanoid_state_estimation"
                    ),
                    "launch",
                    "asimov_full_tf_pipeline.launch.py",
                ]
            )
        ),
        launch_arguments={
            "use_sim_time":
                use_sim_time,

            "publish_frequency":
                publish_frequency,
        }.items(),
    )

    contract_path = PathJoinSubstitution(
        [
            FindPackageShare(
                "humanoid_description"
            ),
            "config",
            "asimov_urdf_joint_frame_contract.json",
        ]
    )

    watchdog = Node(
        package="humanoid_state_estimation",
        executable="humanoid_pipeline_watchdog",
        name="humanoid_pipeline_watchdog",
        output="screen",
        emulate_tty=False,
        respawn=False,
        parameters=[
            {
                "use_sim_time":
                    ParameterValue(
                        use_sim_time,
                        value_type=bool,
                    ),

                "joint_contract_path":
                    contract_path,

                "source_timeout_sec":
                    ParameterValue(
                        source_timeout_sec,
                        value_type=float,
                    ),

                "output_timeout_sec":
                    ParameterValue(
                        output_timeout_sec,
                        value_type=float,
                    ),

                "recovery_check_count":
                    ParameterValue(
                        recovery_check_count,
                        value_type=int,
                    ),
            }
        ],
    )

    return LaunchDescription(
        [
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
                msg=(
                    "L03-03.45: starting supervised "
                    "full humanoid TF pipeline"
                )
            ),

            full_pipeline,
            watchdog,
        ]
    )
