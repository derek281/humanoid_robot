#!/usr/bin/env python3
"""
Layer 09-03.01 — WinDevPC Dashboard bringup.

Role:
    Windows Development PC / WSL2 dashboard computer.

Starts:
    - FastAPI backend
    - Vite frontend
    - humanoid_dashboard_bridge
    - ROS 2 -> dashboard telemetry/snapshot receivers

Does NOT start:
    - RealSense / LiDAR / microphone / speaker hardware drivers
    - motor / ENCOS drivers
    - JointTrajectoryController
    - safety authority
    - balance / walking controller authority
    - dashboard_position_trajectory_client
    - motion_action_executor via StartAction/StopAction
    - distributed-health aggregator
    - virtual/fake hardware fixtures

Distributed architecture:
    Jetson Orin NX  -- ROS 2 DDS --> WinDevPC dashboard receivers
    NanoPC T6       -- ROS 2 DDS --> WinDevPC dashboard receivers
    WinDevPC        -- ROS 2 DDS --> NanoPC high-level dashboard requests

NanoPC T6 remains the physical control/safety authority.
"""

from __future__ import annotations

import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, LogInfo, TimerAction
from launch.conditions import IfCondition
from launch.substitutions import FindExecutable, LaunchConfiguration, PathJoinSubstitution

from launch_ros.actions import Node


def dashboard_receiver(executable: str, name: str) -> Node:
    """Create one WinDevPC dashboard-side ROS receiver/forwarder."""
    return Node(
        package="humanoid_dashboard_bridge",
        executable=executable,
        name=name,
        output="screen",
    )


def generate_launch_description() -> LaunchDescription:
    # ------------------------------------------------------------------
    # Launch arguments
    # ------------------------------------------------------------------
    project_root = LaunchConfiguration("project_root")

    backend_host = LaunchConfiguration("backend_host")
    backend_port = LaunchConfiguration("backend_port")

    frontend_host = LaunchConfiguration("frontend_host")
    frontend_port = LaunchConfiguration("frontend_port")

    enable_backend = LaunchConfiguration("enable_backend")
    enable_frontend = LaunchConfiguration("enable_frontend")
    enable_ros_bridge = LaunchConfiguration("enable_ros_bridge")
    enable_telemetry_receivers = LaunchConfiguration("enable_telemetry_receivers")

    backend_dir = PathJoinSubstitution(
        [project_root, "dashboard", "backend"]
    )

    frontend_dir = PathJoinSubstitution(
        [project_root, "dashboard", "frontend"]
    )

    bridge_share = get_package_share_directory(
        "humanoid_dashboard_bridge"
    )

    bridge_config = os.path.join(
        bridge_share,
        "config",
        "dashboard_bridge.yaml",
    )

    # ------------------------------------------------------------------
    # Dashboard web application
    # ------------------------------------------------------------------
    backend = ExecuteProcess(
        condition=IfCondition(enable_backend),
        cmd=[
            FindExecutable(name="python3"),
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            backend_host,
            "--no-access-log",
            "--port",
            backend_port,
        ],
        cwd=backend_dir,
        output="screen",
        additional_env={
            "PYTHONUNBUFFERED": "1",
        },
    )

    frontend = ExecuteProcess(
        condition=IfCondition(enable_frontend),
        cmd=[
            FindExecutable(name="npm"),
            "run",
            "dev",
            "--",
            "--host",
            frontend_host,
            "--port",
            frontend_port,
            "--strictPort",
        ],
        cwd=frontend_dir,
        output="screen",
    )

    # ------------------------------------------------------------------
    # Main dashboard ROS 2 bridge
    #
    # It can subscribe to robot data and publish high-level dashboard
    # request topics.
    #
    # It must NOT directly own physical actuator transport/control.
    # ------------------------------------------------------------------
    dashboard_bridge = Node(
        condition=IfCondition(enable_ros_bridge),
        package="humanoid_dashboard_bridge",
        executable="dashboard_bridge",
        name="humanoid_dashboard_bridge",
        output="screen",
        parameters=[
            bridge_config,
            {
                "deployment_mode": "distributed_windevpc_dashboard",
                "target_control_computer": "NANOPC_T6",
                "target_perception_computer": "JETSON_ORIN_NX",

                # Hard WinDevPC authority boundary.
                "physical_output": False,
                "enable_physical_transport": False,

                # DDS subscriptions / high-level Dashboard requests are OK.
                "enable_topic_subscriptions": True,
                "enable_command_publishers": True,
                "enable_service_clients": True,

                # No direct ROS action/controller authority on WinDevPC.
                "enable_action_clients": False,
                "enable_ros2_control_command_interface": False,
                "enable_safety_gated_joint_commands": False,

                # Dashboard-side request generation remains available.
                "enable_motion_arbitration": True,
                "enable_walking_command_backend": True,
                "enable_joystick_backend": True,
                "enable_pose_execution_backend": True,
                "enable_action_execution_backend": True,

                # Read-only robot state is allowed.
                "enable_joint_state_subscription": True,
                "joint_state_topic": "/joint_states",
            },
        ],
    )

    # ------------------------------------------------------------------
    # ROS 2 DDS -> Dashboard receivers/forwarders
    #
    # These do NOT create the physical data.
    #
    # Jetson/NanoPC publish the source ROS topics.
    # DDS carries them to WinDevPC.
    # These nodes adapt/cache/forward them for FastAPI + React.
    # ------------------------------------------------------------------
    telemetry_receivers = [
        dashboard_receiver(
            "dashboard_joint_state_http_forwarder",
            "dashboard_joint_state_http_forwarder",
        ),
        dashboard_receiver(
            "dashboard_dynamic_joint_state_http_forwarder",
            "dashboard_dynamic_joint_state_http_forwarder",
        ),
        dashboard_receiver(
            "dashboard_position_action_state_http_forwarder",
            "dashboard_position_action_state_http_forwarder",
        ),
        dashboard_receiver(
            "dashboard_calibration_bridge",
            "dashboard_calibration_bridge",
        ),
        dashboard_receiver(
            "dashboard_realsense_rgb_snapshot",
            "dashboard_realsense_rgb_snapshot",
        ),
        dashboard_receiver(
            "dashboard_realsense_depth_snapshot",
            "dashboard_realsense_depth_snapshot",
        ),
        dashboard_receiver(
            "dashboard_lidar_snapshot_bridge",
            "dashboard_lidar_snapshot_bridge",
        ),
        dashboard_receiver(
            "dashboard_imu_snapshot_bridge",
            "dashboard_imu_snapshot_bridge",
        ),
        dashboard_receiver(
            "dashboard_microphone_snapshot_bridge",
            "dashboard_microphone_snapshot_bridge",
        ),
        dashboard_receiver(
            "dashboard_speaker_snapshot_bridge",
            "dashboard_speaker_snapshot_bridge",
        ),
        dashboard_receiver(
            "dashboard_bms_snapshot_bridge",
            "dashboard_bms_snapshot_bridge",
        ),
        dashboard_receiver(
            "dashboard_robot_state_snapshot_bridge",
            "dashboard_robot_state_snapshot_bridge",
        ),
        dashboard_receiver(
            "dashboard_nanopc_compute_snapshot_bridge",
            "dashboard_nanopc_compute_snapshot_bridge",
        ),
        dashboard_receiver(
            "dashboard_jetson_compute_snapshot_bridge",
            "dashboard_jetson_compute_snapshot_bridge",
        ),
        dashboard_receiver(
            "dashboard_distributed_health_snapshot_bridge",
            "dashboard_distributed_health_snapshot_bridge",
        ),
    ]

    # Start telemetry receivers shortly after FastAPI so HTTP-forwarder
    # processes have a local backend available.
    delayed_telemetry = TimerAction(
        period=2.0,
        condition=IfCondition(enable_telemetry_receivers),
        actions=telemetry_receivers,
    )

    # Start frontend after the backend has begun initialization.
    delayed_frontend = TimerAction(
        period=1.0,
        actions=[frontend],
    )

    return LaunchDescription(
        [
            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_thermal_status_snapshot_bridge",
                name="dashboard_thermal_status_snapshot_bridge",
                output="screen",
            ),

            DeclareLaunchArgument(
                "project_root",
                default_value="/home/member1/robot_project/humanoid_robot",
                description="Humanoid Robot repository root on WinDevPC WSL2.",
            ),
            DeclareLaunchArgument(
                "backend_host",
                default_value="0.0.0.0",
                description="FastAPI bind address.",
            ),
            DeclareLaunchArgument(
                "backend_port",
                default_value="8000",
                description="FastAPI port.",
            ),
            DeclareLaunchArgument(
                "frontend_host",
                default_value="0.0.0.0",
                description="Vite bind address.",
            ),
            DeclareLaunchArgument(
                "frontend_port",
                default_value="4173",
                description="Vite frontend port.",
            ),
            DeclareLaunchArgument(
                "enable_backend",
                default_value="true",
                description="Start FastAPI backend.",
            ),
            DeclareLaunchArgument(
                "enable_frontend",
                default_value="false",
                description="Start Vite frontend.",
            ),
            DeclareLaunchArgument(
                "enable_ros_bridge",
                default_value="true",
                description="Start humanoid_dashboard_bridge.",
            ),
            DeclareLaunchArgument(
                "enable_telemetry_receivers",
                default_value="true",
                description="Start WinDevPC ROS-to-dashboard receivers.",
            ),

            LogInfo(
                msg="============================================================"
            ),
            LogInfo(
                msg="LAYER 09-03.01 — WINDEVPC DASHBOARD BRINGUP"
            ),
            LogInfo(
                msg="Role: dashboard/web/telemetry/request interface"
            ),
            LogInfo(
                msg="Control + safety authority: NANOPC_T6"
            ),
            LogInfo(
                msg="Perception/device source: JETSON_ORIN_NX"
            ),
            LogInfo(
                msg="Transport between computers: ROS 2 DDS"
            ),
            LogInfo(
                msg="No physical actuator authority on WinDevPC"
            ),
            LogInfo(
                msg="No virtual/fake hardware fixtures"
            ),
            LogInfo(
                msg="No distributed-health aggregator on WinDevPC"
            ),
            LogInfo(
                msg="============================================================"
            ),

            backend,
            dashboard_bridge,
            delayed_frontend,
            delayed_telemetry,
        ]
    )
