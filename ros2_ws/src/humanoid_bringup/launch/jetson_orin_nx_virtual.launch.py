#!/usr/bin/env python3

import os

from ament_index_python.packages import (
    get_package_share_directory,
)

from launch import LaunchDescription

from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    LogInfo,
)

from launch.launch_description_sources import (
    PythonLaunchDescriptionSource,
)

from launch.substitutions import (
    LaunchConfiguration,
)


def package_launch(
    package_name,
    launch_filename,
    launch_arguments=None,
):

    package_share = get_package_share_directory(
        package_name
    )

    launch_path = os.path.join(
        package_share,
        "launch",
        launch_filename,
    )

    kwargs = {}

    if launch_arguments:
        kwargs["launch_arguments"] = (
            launch_arguments.items()
        )

    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            launch_path
        ),
        **kwargs,
    )


def generate_launch_description():

    rosbag_filename = LaunchConfiguration(
        "rosbag_filename"
    )

    rosbag_loop = LaunchConfiguration(
        "rosbag_loop"
    )

    # --------------------------------------------------------
    # Virtual Intel RealSense playback
    # --------------------------------------------------------

    realsense_playback = package_launch(
        "humanoid_realsense",
        "layer02_03_realsense_playback.launch.py",
        {
            "rosbag_filename":
                rosbag_filename,

            "rosbag_loop":
                rosbag_loop,

            "enable_pointcloud":
                "false",
        },
    )

    # --------------------------------------------------------
    # Virtual LPX-T1M4-compatible LiDAR
    #
    # Publishes:
    #   /lidar/scan
    #
    # Contract:
    #   frame: lidar_link
    #   range: 0.15 .. 40.0 m
    #   360 degrees
    #   time-varying ranges
    # --------------------------------------------------------

    virtual_lidar = package_launch(
        "humanoid_lidar",
        "layer02_04_lidar_virtual.launch.py",
    )

    # --------------------------------------------------------
    # Existing Jetson compute bringup.
    #
    # All unavailable physical devices are disabled.
    #
    # Perception / RTAB-Map remain enabled.
    # --------------------------------------------------------

    jetson_compute = package_launch(
        "humanoid_bringup",
        "jetson_orin_nx.launch.py",
        {
            "enable_realsense":
                "false",

            "enable_lidar":
                "false",

            "enable_microphone":
                "false",

            "enable_speaker":
                "false",

            "enable_object_detection":
                "true",

            # Temporarily disabled because the current node
            # still defaults to the invalid /root model path.
            "enable_yolo_segmentation":
                "false",

            "enable_rtabmap_slam":
                "true",

            "rgb_topic":
                "/camera/color/image_raw",

            "depth_topic":
                (
                    "/camera/aligned_depth_to_color/"
                    "image_raw"
                ),

            "camera_info_topic":
                "/camera/color/camera_info",

            "scan_topic":
                "/lidar/scan",

            "rtabmap_odom_topic":
                "/rtabmap/odom",
        },
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "rosbag_filename",
                description=(
                    "Absolute path to native "
                    "librealsense .bag recording"
                ),
            ),

            DeclareLaunchArgument(
                "rosbag_loop",
                default_value="true",
            ),

            LogInfo(
                msg=(
                    "========================================"
                )
            ),

            LogInfo(
                msg=(
                    " HUMANOID ROBOT - VIRTUAL JETSON ORIN NX"
                )
            ),

            LogInfo(
                msg=(
                    " RealSense native .bag playback"
                )
            ),

            LogInfo(
                msg=(
                    " Virtual LPX-T1M4-compatible LiDAR"
                )
            ),

            LogInfo(
                msg=(
                    " YOLO + RTAB-Map compute stack"
                )
            ),

            LogInfo(
                msg=(
                    " Physical camera/LiDAR/audio disabled"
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

            realsense_playback,
            virtual_lidar,
            jetson_compute,
        ]
    )


if __name__ == "__main__":
    generate_launch_description()
