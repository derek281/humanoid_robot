"""Launch the complete ASIMOV floating-base and articulated TF tree."""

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
from launch_ros.parameter_descriptions import (
    ParameterValue,
)
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Create the complete ASIMOV TF integration graph."""

    use_sim_time = LaunchConfiguration(
        "use_sim_time"
    )

    estimator_params_file = LaunchConfiguration(
        "estimator_params_file"
    )

    synchronized_state_topic = LaunchConfiguration(
        "synchronized_state_topic"
    )

    floating_base_state_topic = LaunchConfiguration(
        "floating_base_state_topic"
    )

    validated_joint_states_topic = LaunchConfiguration(
        "validated_joint_states_topic"
    )

    odometry_topic = LaunchConfiguration(
        "odometry_topic"
    )

    odom_frame_id = LaunchConfiguration(
        "odom_frame_id"
    )

    base_footprint_frame_id = LaunchConfiguration(
        "base_footprint_frame_id"
    )

    pelvis_frame_id = LaunchConfiguration(
        "pelvis_frame_id"
    )

    publish_frequency = LaunchConfiguration(
        "publish_frequency"
    )

    maximum_quaternion_norm_error = LaunchConfiguration(
        "maximum_quaternion_norm_error"
    )

    max_transport_age_sec = LaunchConfiguration(
        "max_transport_age_sec"
    )

    max_source_joint_age_sec = LaunchConfiguration(
        "max_source_joint_age_sec"
    )

    max_source_skew_sec = LaunchConfiguration(
        "max_source_skew_sec"
    )

    future_tolerance_sec = LaunchConfiguration(
        "future_tolerance_sec"
    )

    position_limit_tolerance_rad = LaunchConfiguration(
        "position_limit_tolerance_rad"
    )

    default_estimator_params_file = PathJoinSubstitution(
        [
            FindPackageShare(
                "humanoid_state_estimation"
            ),
            "config",
            "floating_base_estimator.yaml",
        ]
    )

    joint_contract_path = PathJoinSubstitution(
        [
            FindPackageShare(
                "humanoid_description"
            ),
            "config",
            "asimov_urdf_joint_frame_contract.json",
        ]
    )

    floating_base_pipeline = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution(
                [
                    FindPackageShare(
                        "humanoid_state_estimation"
                    ),
                    "launch",
                    "humanoid_floating_base_pipeline.launch.py",
                ]
            )
        ),
        launch_arguments={
            "use_sim_time":
                use_sim_time,

            "estimator_params_file":
                estimator_params_file,

            "floating_base_state_topic":
                floating_base_state_topic,

            "odometry_topic":
                odometry_topic,

            "odom_frame_id":
                odom_frame_id,

            "base_footprint_frame_id":
                base_footprint_frame_id,

            "pelvis_frame_id":
                pelvis_frame_id,

            "maximum_quaternion_norm_error":
                maximum_quaternion_norm_error,
        }.items(),
    )

    joint_state_adapter = Node(
        package="humanoid_state_processing",
        executable="humanoid_state_to_joint_state",
        name="humanoid_state_to_joint_state",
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

                "input_topic":
                    synchronized_state_topic,

                "output_topic":
                    validated_joint_states_topic,

                "joint_contract_path":
                    joint_contract_path,

                "expected_input_frame_id":
                    "pelvis_imu_link",

                "output_frame_id":
                    pelvis_frame_id,

                "max_transport_age_sec":
                    ParameterValue(
                        max_transport_age_sec,
                        value_type=float,
                    ),

                "max_source_joint_age_sec":
                    ParameterValue(
                        max_source_joint_age_sec,
                        value_type=float,
                    ),

                "max_source_skew_sec":
                    ParameterValue(
                        max_source_skew_sec,
                        value_type=float,
                    ),

                "future_tolerance_sec":
                    ParameterValue(
                        future_tolerance_sec,
                        value_type=float,
                    ),

                "position_limit_tolerance_rad":
                    ParameterValue(
                        position_limit_tolerance_rad,
                        value_type=float,
                    ),
            }
        ],
    )

    articulated_tree = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution(
                [
                    FindPackageShare(
                        "humanoid_description"
                    ),
                    "launch",
                    "asimov_robot_state_publisher.launch.py",
                ]
            )
        ),
        launch_arguments={
            "use_sim_time":
                use_sim_time,

            "publish_frequency":
                publish_frequency,

            "joint_states_topic":
                validated_joint_states_topic,
        }.items(),
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="false",
                description=(
                    "Use simulation time only when /clock "
                    "is active and advancing."
                ),
            ),

            DeclareLaunchArgument(
                "estimator_params_file",
                default_value=(
                    default_estimator_params_file
                ),
                description=(
                    "Floating-base estimator parameter file."
                ),
            ),

            DeclareLaunchArgument(
                "synchronized_state_topic",
                default_value=(
                    "/humanoid/state/synchronized"
                ),
                description=(
                    "Validated synchronized HumanoidState input."
                ),
            ),

            DeclareLaunchArgument(
                "floating_base_state_topic",
                default_value=(
                    "/humanoid/state/floating_base"
                ),
                description=(
                    "Canonical FloatingBaseState output."
                ),
            ),

            DeclareLaunchArgument(
                "validated_joint_states_topic",
                default_value=(
                    "/humanoid/state/"
                    "joint_states_validated"
                ),
                description=(
                    "Validated 25-joint JointState topic."
                ),
            ),

            DeclareLaunchArgument(
                "odometry_topic",
                default_value="/odom",
                description=(
                    "Standard Odometry output topic."
                ),
            ),

            DeclareLaunchArgument(
                "odom_frame_id",
                default_value="odom",
                description=(
                    "Continuous local odometry frame."
                ),
            ),

            DeclareLaunchArgument(
                "base_footprint_frame_id",
                default_value="base_footprint",
                description=(
                    "Planar humanoid navigation root."
                ),
            ),

            DeclareLaunchArgument(
                "pelvis_frame_id",
                default_value="pelvis_link",
                description=(
                    "Physical ASIMOV kinematic root."
                ),
            ),

            DeclareLaunchArgument(
                "publish_frequency",
                default_value="50.0",
                description=(
                    "Maximum robot_state_publisher "
                    "dynamic TF frequency."
                ),
            ),

            DeclareLaunchArgument(
                "maximum_quaternion_norm_error",
                default_value="0.001",
                description=(
                    "Maximum accepted floating-base "
                    "quaternion norm error."
                ),
            ),

            DeclareLaunchArgument(
                "max_transport_age_sec",
                default_value="0.150",
                description=(
                    "Maximum synchronized-state transport age."
                ),
            ),

            DeclareLaunchArgument(
                "max_source_joint_age_sec",
                default_value="0.100",
                description=(
                    "Maximum source joint-state age."
                ),
            ),

            DeclareLaunchArgument(
                "max_source_skew_sec",
                default_value="0.020",
                description=(
                    "Maximum source timestamp skew."
                ),
            ),

            DeclareLaunchArgument(
                "future_tolerance_sec",
                default_value="0.050",
                description=(
                    "Accepted future timestamp tolerance."
                ),
            ),

            DeclareLaunchArgument(
                "position_limit_tolerance_rad",
                default_value="0.005",
                description=(
                    "Joint-position limit tolerance."
                ),
            ),

            LogInfo(
                msg=(
                    "L03-03.42: starting complete "
                    "odom-to-articulated-link TF pipeline"
                )
            ),

            floating_base_pipeline,
            joint_state_adapter,
            articulated_tree,
        ]
    )
