#!/usr/bin/env python3

"""
Launch the ASIMOV v1 synchronized robot-state aggregator.

Inputs
------
/joint_states
    sensor_msgs/msg/JointState

/pelvis_imu_broadcaster/imu
    sensor_msgs/msg/Imu

Outputs
-------
/humanoid/state/synchronized
    humanoid_control_msgs/msg/HumanoidState

/diagnostics
    diagnostic_msgs/msg/DiagnosticArray

The node intentionally has no foot force/torque dependency.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """
    Create the state-aggregator launch description.

    use_sim_time is true for MuJoCo and false for the physical robot.
    """

    use_sim_time = LaunchConfiguration("use_sim_time")

    configuration_file = PathJoinSubstitution(
        [
            FindPackageShare("humanoid_control"),
            "config",
            "state_aggregator.yaml",
        ]
    )

    state_aggregator_node = Node(
        package="humanoid_control",
        executable="humanoid_state_aggregator",
        name="humanoid_state_aggregator",
        output="screen",
        emulate_tty=True,
        parameters=[
            configuration_file,
            {
                "use_sim_time": ParameterValue(
                    use_sim_time,
                    value_type=bool,
                )
            },
        ],
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="true",
                description=(
                    "Use MuJoCo /clock when true. "
                    "Use the system clock on the physical robot when false."
                ),
            ),
            state_aggregator_node,
        ]
    )
