# NanoPC T6 compute telemetry launch.
#
# Owned by humanoid_bringup/nanopc_t6.launch.py.
#
# Public deployment modes:
#   mode:=mujoco
#   mode:=actual
#
# This launch starts ONLY nanopc_compute_monitor.

import os

from ament_index_python.packages import (
    get_package_share_directory,
)

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import (
    LaunchConfiguration,
    PythonExpression,
)
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():

    package_share = get_package_share_directory(
        "humanoid_compute"
    )

    config = os.path.join(
        package_share,
        "config",
        "nanopc_t6_compute.yaml",
    )

    mode = LaunchConfiguration(
        "mode"
    )

    simulation_only = ParameterValue(
        PythonExpression(
            [
                "'",
                mode,
                "' == 'mujoco'",
            ]
        ),
        value_type=bool,
    )

    physical_nanopc = ParameterValue(
        PythonExpression(
            [
                "'",
                mode,
                "' == 'actual'",
            ]
        ),
        value_type=bool,
    )

    physical_transport = ParameterValue(
        PythonExpression(
            [
                "'",
                mode,
                "' == 'actual'",
            ]
        ),
        value_type=bool,
    )

    # Preserve the existing compute monitor's internal vocabulary.
    runtime_mode = PythonExpression(
        [
            "'virtual' if '",
            mode,
            "' == 'mujoco' else 'real'",
        ]
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "mode",
                default_value="mujoco",
                choices=[
                    "mujoco",
                    "actual",
                ],
                description=(
                    "NanoPC deployment mode."
                ),
            ),

            Node(
                package="humanoid_compute",
                executable="nanopc_compute_monitor",
                name="nanopc_compute_monitor",
                output="screen",
                parameters=[
                    config,
                    {
                        "runtime_mode":
                            runtime_mode,

                        "simulation_only":
                            simulation_only,

                        "physical_nanopc":
                            physical_nanopc,

                        "physical_transport":
                            physical_transport,

                        "physical_output":
                            False,
                    },
                ],
            ),
        ]
    )
