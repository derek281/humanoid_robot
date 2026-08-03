"""Launch the complete validated humanoid floating-base pipeline."""

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    LogInfo,
    RegisterEventHandler,
)
from launch.event_handlers import OnProcessStart
from launch.substitutions import (
    LaunchConfiguration,
    PathJoinSubstitution,
)
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Create the complete floating-base pipeline launch description."""

    use_sim_time = LaunchConfiguration(
        "use_sim_time"
    )

    estimator_params_file = LaunchConfiguration(
        "estimator_params_file"
    )

    floating_base_state_topic = LaunchConfiguration(
        "floating_base_state_topic"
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

    maximum_quaternion_norm_error = LaunchConfiguration(
        "maximum_quaternion_norm_error"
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

    estimator_node = Node(
        package="humanoid_state_estimation",
        executable="humanoid_floating_base_estimator",
        name="humanoid_floating_base_estimator",
        output="screen",
        emulate_tty=False,
        respawn=False,
        parameters=[
            estimator_params_file,
            {
                "use_sim_time":
                    use_sim_time,
            },
        ],
    )

    odometry_node = Node(
        package="humanoid_state_estimation",
        executable="humanoid_odometry_publisher",
        name="humanoid_odometry_publisher",
        output="screen",
        emulate_tty=False,
        respawn=False,
        parameters=[
            {
                "use_sim_time":
                    use_sim_time,

                "floating_base_state_topic":
                    floating_base_state_topic,

                "odometry_topic":
                    odometry_topic,

                "odom_frame_id":
                    odom_frame_id,

                "base_footprint_frame_id":
                    base_footprint_frame_id,

                "maximum_quaternion_norm_error":
                    maximum_quaternion_norm_error,
            },
        ],
    )

    odom_tf_node = Node(
        package="humanoid_state_estimation",
        executable="humanoid_odom_tf_publisher",
        name="humanoid_odom_tf_publisher",
        output="screen",
        emulate_tty=False,
        respawn=False,
        parameters=[
            {
                "use_sim_time":
                    use_sim_time,

                "odometry_topic":
                    odometry_topic,

                "odom_frame_id":
                    odom_frame_id,

                "base_footprint_frame_id":
                    base_footprint_frame_id,

                "maximum_quaternion_norm_error":
                    maximum_quaternion_norm_error,
            },
        ],
    )

    pelvis_tf_node = Node(
        package="humanoid_state_estimation",
        executable="humanoid_pelvis_tf_publisher",
        name="humanoid_pelvis_tf_publisher",
        output="screen",
        emulate_tty=False,
        respawn=False,
        parameters=[
            {
                "use_sim_time":
                    use_sim_time,

                "floating_base_state_topic":
                    floating_base_state_topic,

                "odom_frame_id":
                    odom_frame_id,

                "base_footprint_frame_id":
                    base_footprint_frame_id,

                "pelvis_frame_id":
                    pelvis_frame_id,

                "maximum_quaternion_norm_error":
                    maximum_quaternion_norm_error,
            },
        ],
    )

    start_odometry_after_estimator = RegisterEventHandler(
        OnProcessStart(
            target_action=estimator_node,
            on_start=[
                LogInfo(
                    msg=(
                        "L03-03.41 STAGE 2: "
                        "estimator process started; "
                        "starting odometry adapter"
                    )
                ),
                odometry_node,
            ],
        )
    )

    start_tf_after_odometry = RegisterEventHandler(
        OnProcessStart(
            target_action=odometry_node,
            on_start=[
                LogInfo(
                    msg=(
                        "L03-03.41 STAGE 3: "
                        "odometry adapter process started; "
                        "starting both TF publishers"
                    )
                ),
                odom_tf_node,
                pelvis_tf_node,
            ],
        )
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="false",
                description=(
                    "Use ROS simulation time."
                ),
            ),

            DeclareLaunchArgument(
                "estimator_params_file",
                default_value=(
                    default_estimator_params_file
                ),
                description=(
                    "Floating-base estimator YAML file."
                ),
            ),

            DeclareLaunchArgument(
                "floating_base_state_topic",
                default_value=(
                    "/humanoid/state/floating_base"
                ),
                description=(
                    "Canonical FloatingBaseState topic."
                ),
            ),

            DeclareLaunchArgument(
                "odometry_topic",
                default_value="/odom",
                description=(
                    "Standard nav_msgs/Odometry topic."
                ),
            ),

            DeclareLaunchArgument(
                "odom_frame_id",
                default_value="odom",
                description=(
                    "Local continuous odometry frame."
                ),
            ),

            DeclareLaunchArgument(
                "base_footprint_frame_id",
                default_value="base_footprint",
                description=(
                    "Planar humanoid root frame."
                ),
            ),

            DeclareLaunchArgument(
                "pelvis_frame_id",
                default_value="pelvis_link",
                description=(
                    "Physical floating-base frame."
                ),
            ),

            DeclareLaunchArgument(
                "maximum_quaternion_norm_error",
                default_value="0.001",
                description=(
                    "Maximum accepted quaternion norm error."
                ),
            ),

            start_odometry_after_estimator,
            start_tf_after_odometry,

            LogInfo(
                msg=(
                    "L03-03.41 STAGE 1: "
                    "starting floating-base estimator"
                )
            ),

            estimator_node,
        ]
    )
