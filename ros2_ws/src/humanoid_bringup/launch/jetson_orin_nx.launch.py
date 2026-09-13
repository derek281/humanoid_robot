#!/usr/bin/env python3
"""Humanoid Robot - Jetson Orin NX bringup.

One top-level bringup for both:
  hardware_mode:=physical
  hardware_mode:=virtual

Physical mode:
  RealSense D435i physical launch
  SLAMTEC LPX-T1M4 physical launch
  XVF3800 physical ALSA + USB-control launches
  speaker_output backend=alsa

Virtual mode:
  RealSense librealsense bag playback
  deterministic LPX-T1 virtual LaserScan
  XVF3800 production broadcaster with virtual hardware backend
  speaker_output backend=virtual

Compute telemetry:
  humanoid_compute/jetson_compute_monitor
  publishes /humanoid/compute/jetson at 2 Hz by default
  mode follows hardware_mode (virtual or physical)

Perception and RTAB-Map remain optional consumers and are independent
of hardware_mode.
"""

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
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def include_package_launch(package_name, launch_name, launch_arguments=None):
    share = get_package_share_directory(package_name)
    source = PythonLaunchDescriptionSource(
        os.path.join(share, "launch", launch_name)
    )

    kwargs = {}
    if launch_arguments:
        kwargs["launch_arguments"] = launch_arguments.items()

    return IncludeLaunchDescription(source, **kwargs)


def mode_condition(hardware_mode, expected):
    return IfCondition(
        PythonExpression(
            ["'", hardware_mode, "' == '", expected, "'"]
        )
    )


def generate_launch_description():

    # ------------------------------------------------------------------
    # Top-level mode / enable switches
    # ------------------------------------------------------------------

    hardware_mode = LaunchConfiguration("hardware_mode")

    enable_realsense = LaunchConfiguration("enable_realsense")
    enable_lidar = LaunchConfiguration("enable_lidar")
    enable_microphone = LaunchConfiguration("enable_microphone")
    enable_speaker = LaunchConfiguration("enable_speaker")
    enable_jetson_compute = LaunchConfiguration(
        "enable_jetson_compute"
    )

    jetson_compute_rate_hz = LaunchConfiguration(
        "jetson_compute_rate_hz"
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

    # ------------------------------------------------------------------
    # RealSense virtual-device arguments
    # ------------------------------------------------------------------

    rosbag_filename = LaunchConfiguration("rosbag_filename")
    rosbag_loop = LaunchConfiguration("rosbag_loop")
    enable_pointcloud = LaunchConfiguration("enable_pointcloud")

    # ------------------------------------------------------------------
    # Speaker / SLAM arguments
    # ------------------------------------------------------------------

    speaker_alsa_device = LaunchConfiguration(
        "speaker_alsa_device"
    )

    base_frame = LaunchConfiguration("base_frame")
    rgb_topic = LaunchConfiguration("rgb_topic")
    depth_topic = LaunchConfiguration("depth_topic")
    camera_info_topic = LaunchConfiguration("camera_info_topic")
    scan_topic = LaunchConfiguration("scan_topic")
    rtabmap_odom_topic = LaunchConfiguration(
        "rtabmap_odom_topic"
    )

    # ------------------------------------------------------------------
    # Conditions
    # ------------------------------------------------------------------

    physical_mode = mode_condition(
        hardware_mode,
        "physical",
    )

    virtual_mode = mode_condition(
        hardware_mode,
        "virtual",
    )

    # ------------------------------------------------------------------
    # Layer 02-03 RealSense D435i
    # ------------------------------------------------------------------

    realsense_physical_group = GroupAction(
        condition=IfCondition(
            PythonExpression(
                [
                    "'",
                    enable_realsense,
                    "' == 'true' and '",
                    hardware_mode,
                    "' == 'physical'",
                ]
            )
        ),
        actions=[
            LogInfo(
                msg="[JETSON] RealSense: PHYSICAL D435i"
            ),
            include_package_launch(
                "humanoid_realsense",
                "layer02_03_realsense.launch.py",
            ),
        ],
    )

    realsense_virtual_group = GroupAction(
        condition=IfCondition(
            PythonExpression(
                [
                    "'",
                    enable_realsense,
                    "' == 'true' and '",
                    hardware_mode,
                    "' == 'virtual'",
                ]
            )
        ),
        actions=[
            LogInfo(
                msg=(
                    "[JETSON] RealSense: VIRTUAL "
                    "librealsense bag playback"
                )
            ),
            include_package_launch(
                "humanoid_realsense",
                "layer02_03_realsense_playback.launch.py",
                {
                    "rosbag_filename":
                        rosbag_filename,
                    "rosbag_loop":
                        rosbag_loop,
                    "enable_pointcloud":
                        enable_pointcloud,
                },
            ),
        ],
    )

    # ------------------------------------------------------------------
    # Layer 02-04 SLAMTEC LPX-T1M4
    # ------------------------------------------------------------------

    lidar_physical_group = GroupAction(
        condition=IfCondition(
            PythonExpression(
                [
                    "'",
                    enable_lidar,
                    "' == 'true' and '",
                    hardware_mode,
                    "' == 'physical'",
                ]
            )
        ),
        actions=[
            LogInfo(
                msg="[JETSON] LiDAR: PHYSICAL LPX-T1M4"
            ),
            include_package_launch(
                "humanoid_lidar",
                "layer02_04_lpx_t1.launch.py",
            ),
        ],
    )

    lidar_virtual_group = GroupAction(
        condition=IfCondition(
            PythonExpression(
                [
                    "'",
                    enable_lidar,
                    "' == 'true' and '",
                    hardware_mode,
                    "' == 'virtual'",
                ]
            )
        ),
        actions=[
            LogInfo(
                msg=(
                    "[JETSON] LiDAR: VIRTUAL "
                    "LPX-T1 deterministic fixture"
                )
            ),
            include_package_launch(
                "humanoid_lidar",
                "layer02_04_lidar_virtual.launch.py",
            ),
        ],
    )

    # ------------------------------------------------------------------
    # Layer 02-06 ReSpeaker XVF3800
    # ------------------------------------------------------------------

    microphone_physical_group = GroupAction(
        condition=IfCondition(
            PythonExpression(
                [
                    "'",
                    enable_microphone,
                    "' == 'true' and '",
                    hardware_mode,
                    "' == 'physical'",
                ]
            )
        ),
        actions=[
            LogInfo(
                msg="[JETSON] XVF3800: PHYSICAL ALSA + USB control"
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

    microphone_virtual_group = GroupAction(
        condition=IfCondition(
            PythonExpression(
                [
                    "'",
                    enable_microphone,
                    "' == 'true' and '",
                    hardware_mode,
                    "' == 'virtual'",
                ]
            )
        ),
        actions=[
            LogInfo(
                msg=(
                    "[JETSON] XVF3800: VIRTUAL HARDWARE "
                    "backend using production broadcaster"
                )
            ),
            include_package_launch(
                "humanoid_microphone",
                "microphone_virtual_hardware_validation.launch.py",
            ),
        ],
    )

    # ------------------------------------------------------------------
    # Layer 02-07 Speaker
    # ------------------------------------------------------------------

    speaker_share = get_package_share_directory(
        "humanoid_speaker"
    )

    speaker_config = os.path.join(
        speaker_share,
        "config",
        "speaker.yaml",
    )

    speaker_supervisor_config = os.path.join(
        speaker_share,
        "config",
        "speaker_supervisor.yaml",
    )

    speaker_physical_group = GroupAction(
        condition=IfCondition(
            PythonExpression(
                [
                    "'",
                    enable_speaker,
                    "' == 'true' and '",
                    hardware_mode,
                    "' == 'physical'",
                ]
            )
        ),
        actions=[
            LogInfo(
                msg="[JETSON] Speaker: PHYSICAL ALSA"
            ),
            Node(
                package="humanoid_speaker",
                executable="speaker_output",
                name="speaker_output",
                output="screen",
                parameters=[
                    speaker_config,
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
                    speaker_supervisor_config,
                ],
            ),
        ],
    )

    speaker_virtual_group = GroupAction(
        condition=IfCondition(
            PythonExpression(
                [
                    "'",
                    enable_speaker,
                    "' == 'true' and '",
                    hardware_mode,
                    "' == 'virtual'",
                ]
            )
        ),
        actions=[
            LogInfo(
                msg="[JETSON] Speaker: VIRTUAL backend"
            ),
            Node(
                package="humanoid_speaker",
                executable="speaker_output",
                name="speaker_output",
                output="screen",
                parameters=[
                    speaker_config,
                    {
                        "backend": "virtual",
                    },
                ],
            ),
            Node(
                package="humanoid_speaker",
                executable="speaker_supervisor",
                name="speaker_supervisor",
                output="screen",
                parameters=[
                    speaker_supervisor_config,
                ],
            ),
        ],
    )

    # ------------------------------------------------------------------
    # Jetson compute telemetry
    #
    # Canonical distributed-health source for WinDev dashboard:
    #   /humanoid/compute/jetson  [std_msgs/msg/String JSON]
    #
    # The monitor follows hardware_mode:
    #   virtual  -> Linux host metrics + explicit virtual GPU fixture
    #   physical -> Linux host metrics + NVIDIA tegrastats when available
    #
    # Jetson has no actuator/safety authority.
    # ------------------------------------------------------------------

    jetson_compute_group = GroupAction(
        condition=IfCondition(
            enable_jetson_compute
        ),
        actions=[
            LogInfo(
                msg=[
                    "[JETSON] Compute telemetry: mode=",
                    hardware_mode,
                    " rate_hz=",
                    jetson_compute_rate_hz,
                ]
            ),
            Node(
                package="humanoid_compute",
                executable="jetson_compute_monitor",
                name="jetson_compute_monitor",
                output="screen",
                parameters=[
                    {
                        "mode": ParameterValue(
                            hardware_mode,
                            value_type=str,
                        ),
                        "publish_rate_hz": ParameterValue(
                            jetson_compute_rate_hz,
                            value_type=float,
                        ),
                    }
                ],
            ),
        ],
    )

    # ------------------------------------------------------------------
    # Layer 06-01 YOLO object detection
    # ------------------------------------------------------------------

    object_detection_group = GroupAction(
        condition=IfCondition(
            enable_object_detection
        ),
        actions=[
            LogInfo(
                msg="[JETSON] Starting YOLO object detection"
            ),
            include_package_launch(
                "humanoid_perception",
                "object_detection.launch.py",
            ),
        ],
    )

    # ------------------------------------------------------------------
    # Layer 06-02 YOLO segmentation
    # ------------------------------------------------------------------

    segmentation_group = GroupAction(
        condition=IfCondition(
            enable_yolo_segmentation
        ),
        actions=[
            LogInfo(
                msg="[JETSON] Starting YOLO segmentation"
            ),
            Node(
                package="humanoid_perception",
                executable="yolo_segmentation_node",
                name="yolo_segmentation_node",
                output="screen",
            ),
        ],
    )

    # ------------------------------------------------------------------
    # Layer 06-08 RTAB-Map RGB-D + LiDAR SLAM
    # ------------------------------------------------------------------

    rtabmap_group = GroupAction(
        condition=IfCondition(
            enable_rtabmap_slam
        ),
        actions=[
            LogInfo(
                msg="[JETSON] Starting RTAB-Map RGB-D + LiDAR SLAM"
            ),
            Node(
                package="rtabmap_odom",
                executable="rgbd_odometry",
                name="rgbd_odometry",
                namespace="rtabmap",
                output="screen",
                parameters=[
                    {
                        "frame_id": base_frame,
                        "approx_sync": True,
                        "subscribe_rgb": True,
                        "subscribe_depth": True,
                    }
                ],
                remappings=[
                    ("rgb/image", rgb_topic),
                    ("depth/image", depth_topic),
                    ("rgb/camera_info", camera_info_topic),
                    ("odom", rtabmap_odom_topic),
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
                        "frame_id": base_frame,
                        "subscribe_rgb": True,
                        "subscribe_depth": True,
                        "subscribe_scan": True,
                        "approx_sync": True,
                        "publish_tf": True,
                        "Mem/IncrementalMemory": "true",
                        "RGBD/NeighborLinkRefining": "true",
                    }
                ],
                remappings=[
                    ("rgb/image", rgb_topic),
                    ("depth/image", depth_topic),
                    ("rgb/camera_info", camera_info_topic),
                    ("scan", scan_topic),
                    ("odom", rtabmap_odom_topic),
                ],
            ),
        ],
    )

    # ------------------------------------------------------------------
    # Launch description
    # ------------------------------------------------------------------

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "hardware_mode",
                default_value="physical",
                description=(
                    "Jetson Layer-02 backend: physical or virtual"
                ),
                choices=["physical", "virtual"],
            ),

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
                "enable_jetson_compute",
                default_value="true",
                description=(
                    "Start Jetson CPU/GPU/RAM/temperature/power "
                    "telemetry publisher"
                ),
            ),

            DeclareLaunchArgument(
                "jetson_compute_rate_hz",
                default_value="2.0",
                description=(
                    "Jetson compute telemetry publish rate in Hz"
                ),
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
                "rosbag_filename",
                default_value="",
                description=(
                    "librealsense .bag used when "
                    "hardware_mode=virtual"
                ),
            ),

            DeclareLaunchArgument(
                "rosbag_loop",
                default_value="true",
            ),

            DeclareLaunchArgument(
                "enable_pointcloud",
                default_value="false",
            ),

            DeclareLaunchArgument(
                "speaker_alsa_device",
                default_value="default",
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
                    "/camera/aligned_depth_to_color/image_raw"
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

            LogInfo(
                msg="========================================"
            ),
            LogInfo(
                msg=" HUMANOID ROBOT - JETSON ORIN NX"
            ),
            LogInfo(
                msg=[
                    " Hardware mode: ",
                    hardware_mode,
                ]
            ),
            LogInfo(
                msg=" No actuator/safety authority"
            ),
            LogInfo(
                msg="========================================"
            ),

            realsense_physical_group,
            realsense_virtual_group,

            lidar_physical_group,
            lidar_virtual_group,

            microphone_physical_group,
            microphone_virtual_group,

            speaker_physical_group,
            speaker_virtual_group,

            jetson_compute_group,

            object_detection_group,
            segmentation_group,
            rtabmap_group,
        ]
    )
