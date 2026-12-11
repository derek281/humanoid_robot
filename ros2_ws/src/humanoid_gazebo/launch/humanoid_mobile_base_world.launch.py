#!/usr/bin/env python3

import os

import xacro

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    TimerAction,
)
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

def generate_launch_description():
    """Launch the custom humanoid mobile base in Gazebo Classic."""

    # ============================================================
    # Launch arguments
    # ============================================================

    use_sim_time = LaunchConfiguration("use_sim_time")
    gui = LaunchConfiguration("gui")

    declare_use_sim_time = DeclareLaunchArgument(
        "use_sim_time",
        default_value="true",
        description="Use Gazebo simulation time from /clock",
    )

    # ============================================================
    # Package paths
    # ============================================================

    humanoid_gazebo_share = get_package_share_directory(
        "humanoid_gazebo"
    )

    gazebo_ros_share = get_package_share_directory(
        "gazebo_ros"
    )

    world_file = os.path.join(
        humanoid_gazebo_share,
        "worlds",
        "humanoid_slam_room.world",
    )

    xacro_file = os.path.join(
        humanoid_gazebo_share,
        "urdf",
        "humanoid_mobile_base.urdf.xacro",
    )

    gzserver_launch_file = os.path.join(
        gazebo_ros_share,
        "launch",
        "gzserver.launch.py",
    )

    gzclient_launch_file = os.path.join(
        gazebo_ros_share,
        "launch",
        "gzclient.launch.py",
    )

    # ============================================================
    # Required-file validation
    # ============================================================

    required_files = [
        world_file,
        xacro_file,
        gzserver_launch_file,
        gzclient_launch_file,
    ]

    for required_file in required_files:
        if not os.path.isfile(required_file):
            raise FileNotFoundError(
                f"Required file was not found: {required_file}"
            )

    # ============================================================
    # Process Xacro
    # ============================================================

    robot_description_xml = xacro.process_file(
        xacro_file
    ).toxml()

    # ============================================================
    # Gazebo server
    # ============================================================

    gazebo_server = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            gzserver_launch_file
        ),
        launch_arguments={
            "world": world_file,
            "verbose": "true",
            "pause": "false",
            "init": "true",
            "factory": "true",
            "force_system": "true",
            "server_required": "true",
        }.items(),
    )

    # ============================================================
    # Gazebo client
    # ============================================================

    gazebo_client = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            gzclient_launch_file
        ),
        condition=IfCondition(gui),
    )

    # ============================================================
    # Robot State Publisher
    # ============================================================

    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        name="robot_state_publisher",
        output="screen",
        parameters=[
            {
                "robot_description": robot_description_xml,
                "use_sim_time": ParameterValue(
                    use_sim_time,
                    value_type=bool,
                ),
            }
        ],
    )

    # ============================================================
    # Spawn robot
    # ============================================================

    spawn_robot = Node(
        package="gazebo_ros",
        executable="spawn_entity.py",
        name="spawn_humanoid_mobile_base",
        output="screen",
        arguments=[
            "-entity",
            "humanoid_mobile_base",
            "-topic",
            "robot_description",
            "-x",
            "0.0",
            "-y",
            "0.0",
            "-z",
            "0.05",
            "-R",
            "0.0",
            "-P",
            "0.0",
            "-Y",
            "0.0",
            "-timeout",
            "60.0",
        ],
    )

    # Wait for Gazebo services before spawning.
    delayed_robot_spawn = TimerAction(
        period=5.0,
        actions=[
            spawn_robot,
        ],
    )

    # ============================================================
    # Launch description
    # ============================================================

    return LaunchDescription(
        [
            declare_use_sim_time,
            DeclareLaunchArgument("gui", default_value="true", description="Start the Gazebo client"),
            gazebo_server,
            gazebo_client,
            robot_state_publisher,
            delayed_robot_spawn,
        ]
    )
