#!/usr/bin/env python3

from __future__ import annotations

import os

from ament_index_python.packages import (
    get_package_share_directory,
)

from launch import (
    LaunchDescription,
)

from launch.actions import (
    DeclareLaunchArgument,
    GroupAction,
    IncludeLaunchDescription,
    LogInfo,
)

from launch.conditions import (
    IfCondition,
)

from launch.launch_description_sources import (
    PythonLaunchDescriptionSource,
)

from launch.substitutions import (
    LaunchConfiguration,
)

from launch_ros.actions import (
    Node,
)


def include_launch(
    package_name: str,
    launch_filename: str,
):

    package_share = (
        get_package_share_directory(
            package_name
        )
    )

    launch_path = os.path.join(
        package_share,
        "launch",
        launch_filename,
    )

    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            launch_path
        )
    )


def generate_launch_description():

    # ========================================================
    # Enable switches
    # ========================================================

    enable_realsense = (
        LaunchConfiguration(
            "enable_realsense"
        )
    )

    enable_lidar = (
        LaunchConfiguration(
            "enable_lidar"
        )
    )

    enable_respeaker = (
        LaunchConfiguration(
            "enable_respeaker"
        )
    )

    enable_speaker = (
        LaunchConfiguration(
            "enable_speaker"
        )
    )

    enable_object_detection = (
        LaunchConfiguration(
            "enable_object_detection"
        )
    )


    # ========================================================
    # Speaker physical ALSA configuration
    # ========================================================

    speaker_alsa_device = (
        LaunchConfiguration(
            "speaker_alsa_device"
        )
    )


    speaker_share = (
        get_package_share_directory(
            "humanoid_speaker"
        )
    )


    speaker_config = os.path.join(
        speaker_share,
        "config",
        "speaker.yaml",
    )


    speaker_supervisor_config = (
        os.path.join(
            speaker_share,
            "config",
            "speaker_supervisor.yaml",
        )
    )


    # ========================================================
    # Physical Intel RealSense
    # ========================================================

    realsense_group = GroupAction(
        condition=IfCondition(
            enable_realsense
        ),

        actions=[

            LogInfo(
                msg=(
                    "[JETSON] Starting physical "
                    "Intel RealSense D435i"
                )
            ),

            include_launch(
                "humanoid_realsense",
                "layer02_03_realsense.launch.py",
            ),
        ],
    )


    # ========================================================
    # Physical SLAMTEC LPX-T1M4
    # ========================================================

    lidar_group = GroupAction(
        condition=IfCondition(
            enable_lidar
        ),

        actions=[

            LogInfo(
                msg=(
                    "[JETSON] Starting physical "
                    "SLAMTEC LPX-T1M4"
                )
            ),

            include_launch(
                "humanoid_lidar",
                "layer02_04_lpx_t1.launch.py",
            ),
        ],
    )


    # ========================================================
    # Physical ReSpeaker XVF3800
    #
    # AUDIO:
    #   microphone_array_broadcaster
    #   microphone_array_supervisor
    #
    # CONTROL:
    #   XVF3800 USB control interface
    #
    # No virtual microphone fixture.
    # ========================================================

    respeaker_group = GroupAction(
        condition=IfCondition(
            enable_respeaker
        ),

        actions=[

            LogInfo(
                msg=(
                    "[JETSON] Starting physical "
                    "ReSpeaker XVF3800 audio"
                )
            ),

            include_launch(
                "humanoid_microphone",
                "microphone_physical_audio.launch.py",
            ),

            LogInfo(
                msg=(
                    "[JETSON] Starting physical "
                    "ReSpeaker XVF3800 USB control"
                )
            ),

            include_launch(
                "humanoid_microphone",
                "microphone_physical_control.launch.py",
            ),
        ],
    )


    # ========================================================
    # Physical speaker
    #
    # IMPORTANT:
    # speaker.yaml has historically been usable with the
    # virtual backend.  Jetson physical bringup explicitly
    # overrides:
    #
    #   backend = alsa
    #
    # Therefore this bringup never silently selects the
    # virtual speaker backend.
    # ========================================================

    speaker_group = GroupAction(
        condition=IfCondition(
            enable_speaker
        ),

        actions=[

            LogInfo(
                msg=(
                    "[JETSON] Starting physical "
                    "speaker using ALSA backend"
                )
            ),

            Node(
                package=(
                    "humanoid_speaker"
                ),

                executable=(
                    "speaker_output"
                ),

                name=(
                    "speaker_output"
                ),

                output=(
                    "screen"
                ),

                parameters=[
                    speaker_config,

                    {
                        "backend":
                            "alsa",

                        "device":
                            speaker_alsa_device,
                    },
                ],
            ),

            Node(
                package=(
                    "humanoid_speaker"
                ),

                executable=(
                    "speaker_supervisor"
                ),

                name=(
                    "speaker_supervisor"
                ),

                output=(
                    "screen"
                ),

                parameters=[
                    speaker_supervisor_config,
                ],
            ),
        ],
    )


    # ========================================================
    # YOLO object detection
    # ========================================================

    object_detection_group = (
        GroupAction(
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

                include_launch(
                    "humanoid_perception",
                    "object_detection.launch.py",
                ),
            ],
        )
    )


    # ========================================================
    # Complete Jetson bringup
    # ========================================================

    return LaunchDescription(
        [

            DeclareLaunchArgument(
                "enable_realsense",

                default_value="true",

                description=(
                    "Start physical Intel "
                    "RealSense D435i"
                ),
            ),

            DeclareLaunchArgument(
                "enable_lidar",

                default_value="true",

                description=(
                    "Start physical SLAMTEC "
                    "LPX-T1M4"
                ),
            ),

            DeclareLaunchArgument(
                "enable_respeaker",

                default_value="true",

                description=(
                    "Start physical ReSpeaker "
                    "XVF3800 microphone array"
                ),
            ),

            DeclareLaunchArgument(
                "enable_speaker",

                default_value="true",

                description=(
                    "Start physical ALSA "
                    "speaker output"
                ),
            ),

            DeclareLaunchArgument(
                "enable_object_detection",

                default_value="true",

                description=(
                    "Start YOLO object detection"
                ),
            ),

            DeclareLaunchArgument(
                "speaker_alsa_device",

                default_value="default",

                description=(
                    "Linux ALSA playback device "
                    "for the physical speaker"
                ),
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
                    " PHYSICAL DEVICE BRINGUP"
                )
            ),

            LogInfo(
                msg=(
                    " RealSense D435i"
                )
            ),

            LogInfo(
                msg=(
                    " SLAMTEC LPX-T1M4"
                )
            ),

            LogInfo(
                msg=(
                    " ReSpeaker XVF3800"
                )
            ),

            LogInfo(
                msg=(
                    " Physical ALSA speaker"
                )
            ),

            LogInfo(
                msg=(
                    " YOLO perception"
                )
            ),

            LogInfo(
                msg=(
                    " No fake/virtual fixtures"
                )
            ),

            LogInfo(
                msg=(
                    "========================================"
                )
            ),


            realsense_group,

            lidar_group,

            respeaker_group,

            speaker_group,

            object_detection_group,
        ]
    )
