from launch import LaunchDescription

from launch.actions import (
    DeclareLaunchArgument,
)

from launch.substitutions import (
    LaunchConfiguration,
    PathJoinSubstitution,
)

from launch_ros.actions import Node

from launch_ros.parameter_descriptions import (
    ParameterValue,
)

from launch_ros.substitutions import (
    FindPackageShare,
)


def generate_launch_description():

    use_sim_time = (
        LaunchConfiguration(
            "use_sim_time"
        )
    )

    control_share = (
        FindPackageShare(
            "humanoid_control"
        )
    )

    mujoco_share = (
        FindPackageShare(
            "humanoid_mujoco"
        )
    )

    parameters = (
        PathJoinSubstitution(
            [
                control_share,
                "config",
                "asimov_v1_wbc_runtime_state_adapter.yaml",
            ]
        )
    )

    mapping_path = (
        PathJoinSubstitution(
            [
                control_share,
                "config",
                "asimov_v1_wbc_model_mapping.yaml",
            ]
        )
    )

    joint_map_path = (
        PathJoinSubstitution(
            [
                mujoco_share,
                "config",
                "mujoco_ros_joint_map.json",
            ]
        )
    )

    model_file = (
        PathJoinSubstitution(
            [
                mujoco_share,
                "models",
                "asimo",
                "xmls",
                "asimov_integration.xml",
            ]
        )
    )

    adapter = Node(
        package="humanoid_control",
        executable="wbc_runtime_state_adapter_node",
        name="wbc_runtime_state_adapter",
        output="screen",
        parameters=[
            parameters,
            {
                "use_sim_time":
                    ParameterValue(
                        use_sim_time,
                        value_type=bool,
                    ),

                "mapping_path":
                    mapping_path,

                "joint_map_path":
                    joint_map_path,

                "model_file":
                    model_file,
            },
        ],
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="true",
            ),

            adapter,
        ]
    )
