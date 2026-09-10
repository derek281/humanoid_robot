#!/usr/bin/env python3

from __future__ import annotations

import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    GroupAction,
    IncludeLaunchDescription,
    LogInfo,
)
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

from launch_ros.actions import Node


def include_package_launch(
    package_name: str,
    launch_filename: str,
):
    share = get_package_share_directory(
        package_name
    )

    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                share,
                "launch",
                launch_filename,
            )
        )
    )


def generate_launch_description():

    enable_realsense = LaunchConfiguration(
        "enable_realsense"
    )

    enable_lidar = LaunchConfiguration(
        "enable_lidar"
    )

    enable_microphone = LaunchConfiguration(
        "enable_microphone"
    )

    enable_speaker = LaunchConfiguration(
        "enable_speaker"
    )

    enable_object_detection = LaunchConfiguration(
        "enable_object_detection"
    )

    enable_yolo_segmentation = LaunchConfiguration(
        "enable_yolo_segmentation"
    )

    enable_rtabmap_slam = LaunchConfiguration(
        "enable_rtabmap_slam"
    )

    base_frame = LaunchConfiguration(
        "base_frame"
    )

    rgb_topic = LaunchConfiguration(
        "rgb_topic"
    )

    depth_topic = LaunchConfiguration(
        "depth_topic"
    )

    camera_info_topic = LaunchConfiguration(
        "camera_info_topic"
    )

    scan_topic = LaunchConfiguration(
        "scan_topic"
    )

    rtabmap_odom_topic = LaunchConfiguration(
        "rtabmap_odom_topic"
    )

    speaker_alsa_device = LaunchConfiguration(
        "speaker_alsa_device"
    )

    # --------------------------------------------------------
    # Layer 02-03: Intel RealSense D435i
    # --------------------------------------------------------

    realsense_group = GroupAction(
        condition=IfCondition(
            enable_realsense
        ),
        actions=[
            LogInfo(
                msg=(
                    "[JETSON] Starting RealSense D435i"
                )
            ),
            include_package_launch(
                "humanoid_realsense",
                "layer02_03_realsense.launch.py",
            ),
        ],
    )

    # --------------------------------------------------------
    # Layer 02-04: SLAMTEC LPX-T1M4 LiDAR
    # --------------------------------------------------------

    lidar_group = GroupAction(
        condition=IfCondition(
            enable_lidar
        ),
        actions=[
            LogInfo(
                msg=(
                    "[JETSON] Starting SLAMTEC "
                    "LPX-T1M4 LiDAR"
                )
            ),
            include_package_launch(
                "humanoid_lidar",
                "layer02_04_lpx_t1.launch.py",
            ),
        ],
    )

    # --------------------------------------------------------
    # Layer 02-06: ReSpeaker XVF3800
    # --------------------------------------------------------

    microphone_group = GroupAction(
        condition=IfCondition(
            enable_microphone
        ),
        actions=[
            LogInfo(
                msg=(
                    "[JETSON] Starting XVF3800 "
                    "audio interface"
                )
            ),
            include_package_launch(
                "humanoid_microphone",
                "microphone_physical_audio.launch.py",
            ),
            include_package_launch(
                "humanoid_microphone",
                "microphone_physical_control.launch.py",
            ),
        ],
    )

    # --------------------------------------------------------
    # Layer 02-07: speaker
    # --------------------------------------------------------

    speaker_share = get_package_share_directory(
        "humanoid_speaker"
    )

    speaker_group = GroupAction(
        condition=IfCondition(
            enable_speaker
        ),
        actions=[
            LogInfo(
                msg=(
                    "[JETSON] Starting physical "
                    "ALSA speaker"
                )
            ),
            Node(
                package="humanoid_speaker",
                executable="speaker_output",
                name="speaker_output",
                output="screen",
                parameters=[
                    os.path.join(
                        speaker_share,
                        "config",
                        "speaker.yaml",
                    ),
                    {
                        "backend": "alsa",
                        "alsa_device":
                            speaker_alsa_device,
                    },
                ],
            ),
            Node(
                package="humanoid_speaker",
                executable="speaker_supervisor",
                name="speaker_supervisor",
                output="screen",
                parameters=[
                    os.path.join(
                        speaker_share,
                        "config",
                        "speaker_supervisor.yaml",
                    ),
                ],
            ),
        ],
    )

    # --------------------------------------------------------
    # Layer 06-01: YOLO object detection
    # --------------------------------------------------------

    object_detection_group = GroupAction(
        condition=IfCondition(
            enable_object_detection
        ),
        actions=[
            LogInfo(
                msg=(
                    "[JETSON] Starting YOLO "
                    "object detection"
                )
            ),
            include_package_launch(
                "humanoid_perception",
                "object_detection.launch.py",
            ),
        ],
    )

    # --------------------------------------------------------
    # Layer 06-02: YOLO segmentation
    #
    # The project already installs:
    #   humanoid_perception/yolo_segmentation_node
    #
    # Keep its own declared/default parameters here rather
    # than inventing a second segmentation configuration.
    # --------------------------------------------------------

    segmentation_group = GroupAction(
        condition=IfCondition(
            enable_yolo_segmentation
        ),
        actions=[
            LogInfo(
                msg=(
                    "[JETSON] Starting YOLO "
                    "segmentation"
                )
            ),
            Node(
                package="humanoid_perception",
                executable="yolo_segmentation_node",
                name="yolo_segmentation_node",
                output="screen",
                parameters=[
                    {
                        "model_path": (
                            "/home/member1/robot_project/"
                            "humanoid_robot/ros2_ws/src/"
                            "humanoid_perception/offline_pkg/"
                            "05_MODELS/yolov8n-seg.pt"
                        ),
                    },
                ],
            ),
        ],
    )

    # --------------------------------------------------------
    # Layer 06-08: RTAB-Map SLAM
    #
    # Jetson owns perception / SLAM processing.
    # This group runs:
    #   1. RTAB-Map RGB-D odometry
    #   2. RTAB-Map SLAM
    #
    # Inputs:
    #   RealSense RGB
    #   RealSense aligned depth
    #   CameraInfo
    #   LPX-T1M4 LaserScan
    #
    # Output odometry is namespaced as /rtabmap/odom so it
    # does not silently replace the robot's main odometry.
    # --------------------------------------------------------

    rtabmap_group = GroupAction(
        condition=IfCondition(
            enable_rtabmap_slam
        ),
        actions=[
            LogInfo(
                msg=(
                    "[JETSON] Starting RTAB-Map "
                    "RGB-D + LiDAR SLAM"
                )
            ),

            Node(
                package="rtabmap_odom",
                executable="rgbd_odometry",
                name="rgbd_odometry",
                namespace="rtabmap",
                output="screen",
                parameters=[
                    {
                        "frame_id":
                            base_frame,
                        "approx_sync":
                            True,
                        "subscribe_rgb":
                            True,
                        "subscribe_depth":
                            True,
                    },
                ],
                remappings=[
                    (
                        "rgb/image",
                        rgb_topic,
                    ),
                    (
                        "depth/image",
                        depth_topic,
                    ),
                    (
                        "rgb/camera_info",
                        camera_info_topic,
                    ),
                    (
                        "odom",
                        rtabmap_odom_topic,
                    ),
                ],
            ),

            Node(
                package="rtabmap_slam",
                executable="rtabmap",
                name="rtabmap",
                namespace="rtabmap",
                output="screen",
                parameters=[
                    {
                        "frame_id":
                            base_frame,
                        "subscribe_rgb":
                            True,
                        "subscribe_depth":
                            True,
                        "subscribe_scan":
                            True,
                        "approx_sync":
                            True,
                        "publish_tf":
                            True,
                        "Mem/IncrementalMemory":
                            "true",
                        "RGBD/NeighborLinkRefining":
                            "true",
                    },
                ],
                remappings=[
                    (
                        "rgb/image",
                        rgb_topic,
                    ),
                    (
                        "depth/image",
                        depth_topic,
                    ),
                    (
                        "rgb/camera_info",
                        camera_info_topic,
                    ),
                    (
                        "scan",
                        scan_topic,
                    ),
                    (
                        "odom",
                        rtabmap_odom_topic,
                    ),
                ],
            ),
        ],
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "enable_realsense",
                default_value="true",
            ),

            DeclareLaunchArgument(
                "enable_lidar",
                default_value="true",
            ),

            DeclareLaunchArgument(
                "enable_microphone",
                default_value="true",
            ),

            DeclareLaunchArgument(
                "enable_speaker",
                default_value="true",
            ),

            DeclareLaunchArgument(
                "enable_object_detection",
                default_value="true",
            ),

            DeclareLaunchArgument(
                "enable_yolo_segmentation",
                default_value="true",
            ),

            DeclareLaunchArgument(
                "enable_rtabmap_slam",
                default_value="true",
            ),

            DeclareLaunchArgument(
                "base_frame",
                default_value="base_link",
            ),

            DeclareLaunchArgument(
                "rgb_topic",
                default_value="/camera/color/image_raw",
            ),

            DeclareLaunchArgument(
                "depth_topic",
                default_value=(
                    "/camera/aligned_depth_to_color/"
                    "image_raw"
                ),
            ),

            DeclareLaunchArgument(
                "camera_info_topic",
                default_value="/camera/color/camera_info",
            ),

            DeclareLaunchArgument(
                "scan_topic",
                default_value="/lidar/scan",
            ),

            DeclareLaunchArgument(
                "rtabmap_odom_topic",
                default_value="/rtabmap/odom",
            ),

            DeclareLaunchArgument(
                "speaker_alsa_device",
                default_value="default",
            ),

            LogInfo(
                msg=(
                    "========================================"
                )
            ),
            LogInfo(
                msg=(
                    " HUMANOID ROBOT - JETSON ORIN NX"
                )
            ),
            LogInfo(
                msg=(
                    " RealSense + LPX-T1M4 + XVF3800"
                )
            ),
            LogInfo(
                msg=(
                    " YOLO detection + YOLO segmentation"
                )
            ),
            LogInfo(
                msg=(
                    " RTAB-Map RGB-D + LiDAR SLAM"
                )
            ),
            LogInfo(
                msg=(
                    " No actuator/safety authority"
                )
            ),
            LogInfo(
                msg=(
                    "========================================"
                )
            ),

            realsense_group,
            lidar_group,
            microphone_group,
            speaker_group,
            object_detection_group,
            segmentation_group,
            rtabmap_group,
        ]
    )
