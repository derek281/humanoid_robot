#!/usr/bin/env python3

import os

import xacro

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.actions import TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource

from launch_ros.actions import Node

def generate_launch_description():
    """
    Launch the custom humanoid mobile base in Gazebo Classic.

    This launch file performs the following operations:

    1. Locates the humanoid_gazebo package.
    2. Locates the custom Gazebo world.
    3. Locates and processes the mobile-base Xacro file.
    4. Starts robot_state_publisher.
    5. Starts Gazebo Classic.
    6. Spawns the custom mobile-base robot.
    """

    humanoid_gazebo_share = get_package_share_directory(
        "humanoid_gazebo"
    )

    gazebo_ros_share = get_package_share_directory(
        "gazebo_ros"
    )

    world_file = os.path.join(
        humanoid_gazebo_share,
        "worlds",
        "humanoid_slam_test.world",
    )

    xacro_file = os.path.join(
        humanoid_gazebo_share,
        "urdf",
        "humanoid_mobile_base.urdf.xacro",
    )

    gazebo_launch_file = os.path.join(
        gazebo_ros_share,
        "launch",
        "gazebo.launch.py",
    )

    if not os.path.isfile(world_file):
        raise FileNotFoundError(
            f"Gazebo world file was not found: {world_file}"
        )

    if not os.path.isfile(xacro_file):
        raise FileNotFoundError(
            f"Robot Xacro file was not found: {xacro_file}"
        )

    if not os.path.isfile(gazebo_launch_file):
        raise FileNotFoundError(
            f"gazebo_ros launch file was not found: "
            f"{gazebo_launch_file}"
        )

    robot_description_xml = xacro.process_file(
        xacro_file
    ).toxml()

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            gazebo_launch_file
        ),
        launch_arguments={
            "world": world_file,
            "verbose": "true",
            "pause": "false",
            "gui": "true",
        }.items(),
    )

    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        name="robot_state_publisher",
        output="screen",
        parameters=[
            {
                "robot_description": robot_description_xml,
                "use_sim_time": True,
            }
        ],
    )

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
            "-Y",
            "0.0",
        ],
    )

    delayed_robot_spawn = TimerAction(
        period=3.0,
        actions=[
            spawn_robot
        ],
    )

    return LaunchDescription(
        [
            gazebo,
            robot_state_publisher,
            delayed_robot_spawn,
        ]
    )
