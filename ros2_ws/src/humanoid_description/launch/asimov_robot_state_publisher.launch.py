#!/usr/bin/env python3

# Copyright 2026 Robot Development Team
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Launch the canonical ASIMOV robot_state_publisher.

TF ownership:
- robot_state_publisher owns the articulated tree below pelvis_link.
- It does not publish map, odom, base_footprint, or floating-base TF.
- Joint input is remapped to the validated 25-joint state topic.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import (
    Command,
    FindExecutable,
    LaunchConfiguration,
    PathJoinSubstitution,
)
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Create the ASIMOV TF-description launch graph."""

    use_sim_time = LaunchConfiguration("use_sim_time")
    publish_frequency = LaunchConfiguration("publish_frequency")
    joint_states_topic = LaunchConfiguration("joint_states_topic")

    xacro_file = PathJoinSubstitution(
        [
            FindPackageShare("humanoid_description"),
            "urdf",
            "asimov",
            "asimov.urdf.xacro",
        ]
    )

    robot_description = ParameterValue(
        Command(
            [
                FindExecutable(name="xacro"),
                " ",
                xacro_file,
            ]
        ),
        value_type=str,
    )

    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        name="asimov_robot_state_publisher",
        output="screen",
        parameters=[
            {
                "robot_description": robot_description,
                "use_sim_time": ParameterValue(
                    use_sim_time,
                    value_type=bool,
                ),
                "publish_frequency": ParameterValue(
                    publish_frequency,
                    value_type=float,
                ),
                "ignore_timestamp": False,
            }
        ],
        remappings=[
            (
                "joint_states",
                joint_states_topic,
            )
        ],
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="false",
                description=(
                    "Use the ROS simulation clock. Set true only "
                    "when a valid /clock publisher is running."
                ),
            ),
            DeclareLaunchArgument(
                "publish_frequency",
                default_value="50.0",
                description=(
                    "Maximum dynamic TF publication frequency."
                ),
            ),
            DeclareLaunchArgument(
                "joint_states_topic",
                default_value=(
                    "/humanoid/state/"
                    "joint_states_validated"
                ),
                description=(
                    "Validated canonical 25-joint JointState topic."
                ),
            ),
            robot_state_publisher,
        ]
    )
