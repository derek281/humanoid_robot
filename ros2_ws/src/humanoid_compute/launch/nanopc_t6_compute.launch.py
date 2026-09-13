import os

from ament_index_python.packages import (
    get_package_share_directory,
)

from launch import LaunchDescription

from launch.actions import (
    DeclareLaunchArgument,
)

from launch.substitutions import (
    LaunchConfiguration,
    PythonExpression,
)

from launch_ros.actions import Node

from launch_ros.parameter_descriptions import (
    ParameterValue,
)


def generate_launch_description():

    package_share = (
        get_package_share_directory(
            "humanoid_compute"
        )
    )

    config = os.path.join(
        package_share,
        "config",
        "nanopc_t6_compute.yaml",
    )

    mode = LaunchConfiguration(
        "mode"
    )

    is_virtual = ParameterValue(
        PythonExpression(
            [
                "'",
                mode,
                "' == 'virtual'",
            ]
        ),
        value_type=bool,
    )

    is_real = ParameterValue(
        PythonExpression(
            [
                "'",
                mode,
                "' == 'real'",
            ]
        ),
        value_type=bool,
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "mode",
                default_value="virtual",
                choices=[
                    "virtual",
                    "real",
                ],
                description=(
                    "NanoPC compute deployment mode"
                ),
            ),

            Node(
                package="humanoid_compute",
                executable=(
                    "nanopc_compute_monitor"
                ),
                name=(
                    "nanopc_compute_monitor"
                ),
                output="screen",

                parameters=[
                    config,

                    {
                        "runtime_mode":
                            mode,

                        "simulation_only":
                            is_virtual,

                        "physical_nanopc":
                            is_real,

                        "physical_transport":
                            is_real,
                    },
                ],
            ),
        ]
    )
