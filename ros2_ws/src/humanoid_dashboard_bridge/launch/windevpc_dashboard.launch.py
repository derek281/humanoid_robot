#!/usr/bin/env python3

"""
Humanoid Robot - WinDevPC Dashboard bringup.

Purpose
-------
Start the Dashboard development/runtime stack on WinDevPC WSL2:

    ROS 2 DDS telemetry
        -> humanoid_dashboard_bridge nodes
        -> FastAPI backend
        -> Vite frontend
        -> Windows browser

This is a WinDevPC dashboard bringup, not a physical robot authority bringup.

Important safety/architecture rules
-----------------------------------
- No fake/virtual ROS fixtures are started by this launch file.
- /joint_states is subscriber-only from the dashboard side.
- Real/simulation sensor and robot-state publishers remain external.
- NanoPC T6 remains final control/safety authority on the physical robot.
- Legacy dashboard motion/action clients are disabled by default.
- Ctrl+C on ros2 launch stops the child backend/frontend processes launched here.
"""

from __future__ import annotations

import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    ExecuteProcess,
    GroupAction,
    LogInfo,
    SetEnvironmentVariable,
    TimerAction,
)
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def dashboard_node(
    executable: str,
    *,
    name: str | None = None,
    parameters=None,
):
    """Create a humanoid_dashboard_bridge ROS 2 node."""

    return Node(
        package="humanoid_dashboard_bridge",
        executable=executable,
        name=name or executable,
        output="screen",
        parameters=parameters or [],
    )


def generate_launch_description():

    # ========================================================
    # Launch arguments
    # ========================================================

    project_root = LaunchConfiguration("project_root")

    ros_domain_id = LaunchConfiguration("ros_domain_id")
    rmw_implementation = LaunchConfiguration("rmw_implementation")
    use_sim_time = LaunchConfiguration("use_sim_time")

    enable_backend = LaunchConfiguration("enable_backend")
    enable_frontend = LaunchConfiguration("enable_frontend")

    enable_main_bridge = LaunchConfiguration("enable_main_bridge")
    enable_sensor_bridges = LaunchConfiguration("enable_sensor_bridges")
    enable_perception_bridges = LaunchConfiguration(
        "enable_perception_bridges"
    )
    enable_robot_state_bridges = LaunchConfiguration(
        "enable_robot_state_bridges"
    )
    enable_health_bridges = LaunchConfiguration(
        "enable_health_bridges"
    )

    # Disabled by default because physical control authority belongs on NanoPC T6.
    enable_legacy_control_clients = LaunchConfiguration(
        "enable_legacy_control_clients"
    )

    backend_host = LaunchConfiguration("backend_host")
    backend_port = LaunchConfiguration("backend_port")

    frontend_host = LaunchConfiguration("frontend_host")
    frontend_port = LaunchConfiguration("frontend_port")
    frontend_mode = LaunchConfiguration("frontend_mode")


    # ========================================================
    # Installed dashboard bridge configuration
    # ========================================================

    dashboard_share = get_package_share_directory(
        "humanoid_dashboard_bridge"
    )

    dashboard_config = os.path.join(
        dashboard_share,
        "config",
        "dashboard_bridge.yaml",
    )

    common_parameters = [
        {
            "use_sim_time": use_sim_time,
        },
    ]


    # ========================================================
    # Main dashboard bridge
    # ========================================================

    main_bridge_group = GroupAction(
        condition=IfCondition(enable_main_bridge),
        actions=[
            LogInfo(
                msg="[WINDEVPC] Starting main humanoid dashboard bridge"
            ),

            dashboard_node(
                "dashboard_bridge",
                name="humanoid_dashboard_bridge",
                parameters=[
                    dashboard_config,
                    {
                        "use_sim_time": use_sim_time,
                    },
                ],
            ),
        ],
    )


    # ========================================================
    # Sensor/audio snapshot bridges
    #
    # Subscriber-only dashboard consumers.
    # No fake publishers are launched here.
    # ========================================================

    sensor_bridge_group = GroupAction(
        condition=IfCondition(enable_sensor_bridges),
        actions=[
            LogInfo(
                msg=(
                    "[WINDEVPC] Starting real-topic sensor/audio "
                    "dashboard bridges"
                )
            ),

            dashboard_node(
                "dashboard_realsense_rgb_snapshot",
                parameters=common_parameters,
            ),

            dashboard_node(
                "dashboard_realsense_depth_snapshot",
                parameters=common_parameters,
            ),

            dashboard_node(
                "dashboard_lidar_snapshot_bridge",
                parameters=common_parameters,
            ),

            dashboard_node(
                "dashboard_microphone_snapshot_bridge",
                parameters=common_parameters,
            ),

            dashboard_node(
                "dashboard_speaker_snapshot_bridge",
                parameters=common_parameters,
            ),
        ],
    )


    # ========================================================
    # Perception bridges
    # ========================================================

    perception_bridge_group = GroupAction(
        condition=IfCondition(enable_perception_bridges),
        actions=[
            LogInfo(
                msg="[WINDEVPC] Starting YOLO/perception dashboard bridges"
            ),

            dashboard_node(
                "dashboard_perception_snapshot_bridge",
                parameters=common_parameters,
            ),

            dashboard_node(
                "dashboard_perception_debug_snapshot_bridge",
                parameters=common_parameters,
            ),
        ],
    )


    # ========================================================
    # Robot-state bridges
    #
    # /joint_states remains externally published by MuJoCo
    # during simulation or the real controller stack on hardware.
    # ========================================================

    robot_state_bridge_group = GroupAction(
        condition=IfCondition(enable_robot_state_bridges),
        actions=[
            LogInfo(
                msg="[WINDEVPC] Starting robot-state dashboard bridges"
            ),

            dashboard_node(
                "dashboard_imu_snapshot_bridge",
                parameters=common_parameters,
            ),

            dashboard_node(
                "dashboard_bms_snapshot_bridge",
                parameters=common_parameters,
            ),

            dashboard_node(
                "dashboard_joint_state_http_forwarder",
                parameters=common_parameters,
            ),
        ],
    )


    # ========================================================
    # Distributed health / rate / compute bridges
    # ========================================================

    health_bridge_group = GroupAction(
        condition=IfCondition(enable_health_bridges),
        actions=[
            LogInfo(
                msg="[WINDEVPC] Starting distributed health/rate bridges"
            ),

            dashboard_node(
                "dashboard_jetson_compute_snapshot_bridge",
                parameters=common_parameters,
            ),

            dashboard_node(
                "dashboard_nanopc_compute_snapshot_bridge",
                parameters=common_parameters,
            ),

            dashboard_node(
                "dashboard_publish_rate_snapshot_bridge",
                parameters=common_parameters,
            ),

            dashboard_node(
                "dashboard_distributed_health_aggregator",
                parameters=common_parameters,
            ),

            dashboard_node(
                "dashboard_distributed_health_snapshot_bridge",
                parameters=common_parameters,
            ),
        ],
    )


    # ========================================================
    # Legacy WinDevPC development control clients
    #
    # OFF by default.
    #
    # These existed in the Dashboard 02 development path.
    # Do not enable them for the final physical deployment unless
    # the command-authority design explicitly requires them.
    # ========================================================

    legacy_control_group = GroupAction(
        condition=IfCondition(enable_legacy_control_clients),
        actions=[
            LogInfo(
                msg=(
                    "[WINDEVPC][WARNING] Starting legacy dashboard "
                    "position-control clients"
                )
            ),

            dashboard_node(
                "dashboard_position_trajectory_client",
                parameters=common_parameters,
            ),

            dashboard_node(
                "dashboard_position_action_client",
                parameters=common_parameters,
            ),

            dashboard_node(
                "dashboard_position_action_state_http_forwarder",
                parameters=common_parameters,
            ),
        ],
    )


    # ========================================================
    # FastAPI backend
    #
    # Equivalent manual command:
    #
    # cd dashboard/backend
    # python3 -m uvicorn app.main:app \
    #   --host 0.0.0.0 --port 8000
    # ========================================================

    backend_process = ExecuteProcess(
        condition=IfCondition(enable_backend),

        cmd=[
            "bash",
            "-lc",
            [
                'cd "$HUMANOID_PROJECT_ROOT/dashboard/backend" '
                "&& exec python3 -m uvicorn app.main:app "
                "--host ",
                backend_host,
                " --port ",
                backend_port,
            ],
        ],

        output="screen",
    )


    # ========================================================
    # Vite frontend
    #
    # frontend_mode:
    #   auto    -> preview if dist/ exists, otherwise dev
    #   preview -> npm run preview
    #   dev     -> npm run dev
    #
    # The local Node installation used by this project is added
    # to PATH before npm is executed.
    # ========================================================

    frontend_process = ExecuteProcess(
        condition=IfCondition(enable_frontend),

        cmd=[
            "bash",
            "-lc",
            [
                'cd "$HUMANOID_PROJECT_ROOT/dashboard/frontend" '
                '&& export PATH="$HOME/.local/opt/node/bin:$PATH" '
                '&& MODE="',
                frontend_mode,
                '" '
                '&& if [ "$MODE" = "preview" ]; then '
                "exec npm run preview -- "
                "--host ",
                frontend_host,
                " --port ",
                frontend_port,
                " --strictPort; "
                'elif [ "$MODE" = "dev" ]; then '
                "exec npm run dev -- "
                "--host ",
                frontend_host,
                " --port ",
                frontend_port,
                " --strictPort; "
                "else "
                'if [ -d dist ] '
                "&& node -e "
                '\'const p=require("./package.json"); '
                "process.exit(p.scripts && p.scripts.preview ? 0 : 1)'"
                "; then "
                "exec npm run preview -- "
                "--host ",
                frontend_host,
                " --port ",
                frontend_port,
                " --strictPort; "
                "else "
                "exec npm run dev -- "
                "--host ",
                frontend_host,
                " --port ",
                frontend_port,
                " --strictPort; "
                "fi; "
                "fi",
            ],
        ],

        output="screen",
    )


    # Give FastAPI a short startup head-start before Vite starts.
    delayed_frontend = TimerAction(
        period=2.0,
        actions=[
            frontend_process,
        ],
    )


    # ========================================================
    # Launch description
    # ========================================================

    return LaunchDescription(
        [
            # ------------------------------------------------
            # Arguments
            # ------------------------------------------------

            DeclareLaunchArgument(
                "project_root",
                default_value=(
                    "/home/member1/robot_project/humanoid_robot"
                ),
                description=(
                    "Humanoid Robot repository root on WinDevPC WSL2"
                ),
            ),

            DeclareLaunchArgument(
                "ros_domain_id",
                default_value="42",
                description=(
                    "ROS 2 DDS domain. Use the same value on "
                    "WinDevPC, Jetson and NanoPC."
                ),
            ),

            DeclareLaunchArgument(
                "rmw_implementation",
                default_value="rmw_cyclonedds_cpp",
                description="ROS 2 DDS RMW implementation",
            ),

            DeclareLaunchArgument(
                "use_sim_time",
                default_value="false",
                description=(
                    "Use /clock. Set true for MuJoCo/simulation runtime."
                ),
            ),

            DeclareLaunchArgument(
                "enable_backend",
                default_value="true",
                description="Start Dashboard FastAPI backend",
            ),

            DeclareLaunchArgument(
                "enable_frontend",
                default_value="true",
                description="Start Dashboard Vite frontend",
            ),

            DeclareLaunchArgument(
                "enable_main_bridge",
                default_value="true",
                description="Start main humanoid_dashboard_bridge node",
            ),

            DeclareLaunchArgument(
                "enable_sensor_bridges",
                default_value="true",
                description=(
                    "Start RGB/depth/LiDAR/microphone/speaker snapshot bridges"
                ),
            ),

            DeclareLaunchArgument(
                "enable_perception_bridges",
                default_value="true",
                description=(
                    "Start YOLO metadata/debug-image snapshot bridges"
                ),
            ),

            DeclareLaunchArgument(
                "enable_robot_state_bridges",
                default_value="true",
                description="Start IMU/BMS/joint-state dashboard bridges",
            ),

            DeclareLaunchArgument(
                "enable_health_bridges",
                default_value="true",
                description=(
                    "Start rate/compute/distributed-health dashboard bridges"
                ),
            ),

            DeclareLaunchArgument(
                "enable_legacy_control_clients",
                default_value="false",
                description=(
                    "Start legacy Dashboard 02 position-action/trajectory "
                    "clients. Keep false for physical robot deployment."
                ),
            ),

            DeclareLaunchArgument(
                "backend_host",
                default_value="0.0.0.0",
                description="FastAPI bind address",
            ),

            DeclareLaunchArgument(
                "backend_port",
                default_value="8000",
                description="FastAPI TCP port",
            ),

            DeclareLaunchArgument(
                "frontend_host",
                default_value="0.0.0.0",
                description="Vite bind address",
            ),

            DeclareLaunchArgument(
                "frontend_port",
                default_value="4173",
                description="Vite TCP port",
            ),

            DeclareLaunchArgument(
                "frontend_mode",
                default_value="auto",
                description="Frontend mode: auto, preview, or dev",
            ),


            # ------------------------------------------------
            # DDS / runtime environment
            # ------------------------------------------------

            SetEnvironmentVariable(
                "ROS_DOMAIN_ID",
                ros_domain_id,
            ),

            SetEnvironmentVariable(
                "ROS_LOCALHOST_ONLY",
                "0",
            ),

            SetEnvironmentVariable(
                "RMW_IMPLEMENTATION",
                rmw_implementation,
            ),

            SetEnvironmentVariable(
                "HUMANOID_PROJECT_ROOT",
                project_root,
            ),


            # ------------------------------------------------
            # Startup banner
            # ------------------------------------------------

            LogInfo(
                msg="==============================================="
            ),

            LogInfo(
                msg=" HUMANOID ROBOT - WINDEVPC DASHBOARD BRINGUP"
            ),

            LogInfo(
                msg=" ROS 2 DDS + dashboard bridges + FastAPI + Vite"
            ),

            LogInfo(
                msg=" No fake/virtual fixtures"
            ),

            LogInfo(
                msg=(
                    " Legacy control clients are OFF by default"
                )
            ),

            LogInfo(
                msg=(
                    " Browser URL: http://localhost:4173"
                )
            ),

            LogInfo(
                msg="==============================================="
            ),


            # ------------------------------------------------
            # Runtime
            # ------------------------------------------------

            backend_process,

            main_bridge_group,

            sensor_bridge_group,

            perception_bridge_group,

            robot_state_bridge_group,

            health_bridge_group,

            legacy_control_group,

            delayed_frontend,
        ]
    )
cd /home/member1/robot_project/humanoid_robot/ros2_ws

cp /PATH/TO/windevpc_dashboard.launch.py \
  src/humanoid_dashboard_bridge/launch/windevpc_dashboard.launch.py

source /opt/ros/humble/setup.bash

colcon build \
  --symlink-install \
  --packages-select humanoid_dashboard_bridge

source install/setup.bash