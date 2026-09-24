"""Launch the complete canonical ASIMOV Layer 03 state pipeline."""

from launch import LaunchContext
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.actions import GroupAction
from launch.actions import IncludeLaunchDescription
from launch.actions import OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import SetRemap
from launch_ros.substitutions import FindPackageShare


def _create_aggregator_group(
    context: LaunchContext,
    *args,
    **kwargs,
):
    """Create the aggregator include with profile-specific output remapping."""
    del args
    del kwargs

    input_profile = LaunchConfiguration("input_profile").perform(context)
    use_sim_time = LaunchConfiguration("use_sim_time")

    if input_profile == "mujoco":
        profile_output_topic = "/humanoid/state/synchronized/mujoco"
    elif input_profile == "real":
        profile_output_topic = "/humanoid/state/synchronized/real"
    else:
        raise RuntimeError(
            "input_profile must be either 'mujoco' or 'real'; "
            f"received '{input_profile}'"
        )

    aggregator_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution(
                [
                    FindPackageShare("humanoid_state_processing"),
                    "launch",
                    "humanoid_state_aggregator.launch.py",
                ]
            )
        ),
        launch_arguments={
            "config_file": PathJoinSubstitution(
                [
                    FindPackageShare("humanoid_state_processing"),
                    "config",
                    "state_aggregator.yaml",
                ]
            ),
            "use_sim_time": use_sim_time,
        }.items(),
    )

    return [
        GroupAction(
            actions=[
                SetRemap(
                    src="/humanoid/state/synchronized",
                    dst=profile_output_topic,
                ),
                aggregator_launch,
            ]
        )
    ]


def generate_launch_description():
    """Build the complete Layer 03 launch description."""
    input_profile = LaunchConfiguration("input_profile")
    use_sim_time = LaunchConfiguration("use_sim_time")
    source_timeout_sec = LaunchConfiguration("source_timeout_sec")
    output_timeout_sec = LaunchConfiguration("output_timeout_sec")
    startup_grace_sec = LaunchConfiguration("startup_grace_sec")
    recovery_check_count = LaunchConfiguration("recovery_check_count")
    validated_joint_states_topic = LaunchConfiguration(
        "validated_joint_states_topic"
    )
    publish_frequency = LaunchConfiguration("publish_frequency")

    estimation_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution(
                [
                    FindPackageShare("humanoid_state_estimation"),
                    "launch",
                    "asimov_profiled_state_pipeline.launch.py",
                ]
            )
        ),
        launch_arguments={
            "input_profile": input_profile,
            "use_sim_time": use_sim_time,
            "source_timeout_sec": source_timeout_sec,
            "output_timeout_sec": output_timeout_sec,
            "startup_grace_sec": startup_grace_sec,
            "recovery_check_count": recovery_check_count,
        }.items(),
    )

    validated_tf_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution(
                [
                    FindPackageShare("humanoid_state_processing"),
                    "launch",
                    "asimov_validated_tf_pipeline.launch.py",
                ]
            )
        ),
        launch_arguments={
            "use_sim_time": use_sim_time,
            "input_topic": "/humanoid/state/synchronized",
            "validated_joint_states_topic": validated_joint_states_topic,
            "publish_frequency": publish_frequency,
        }.items(),
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "input_profile",
                default_value="mujoco",
                description="Selected state-input profile: mujoco or real.",
            ),
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="false",
                description="Use the ROS simulation clock.",
            ),
            DeclareLaunchArgument(
                "source_timeout_sec",
                default_value="0.750",
                description="Maximum allowed source-stream age.",
            ),
            DeclareLaunchArgument(
                "output_timeout_sec",
                default_value="0.750",
                description="Maximum allowed output-stream age.",
            ),
            DeclareLaunchArgument(
                "startup_grace_sec",
                default_value="3.000",
                description="Watchdog startup grace period.",
            ),
            DeclareLaunchArgument(
                "recovery_check_count",
                default_value="10",
                description=(
                    "Consecutive healthy checks required for recovery."
                ),
            ),
            DeclareLaunchArgument(
                "validated_joint_states_topic",
                default_value="/humanoid/state/joint_states_validated",
                description="Validated JointState output topic.",
            ),
            DeclareLaunchArgument(
                "publish_frequency",
                default_value="50.0",
                description="Maximum articulated TF publication frequency.",
            ),
            OpaqueFunction(function=_create_aggregator_group),
            estimation_launch,
            validated_tf_launch,
        ]
    )