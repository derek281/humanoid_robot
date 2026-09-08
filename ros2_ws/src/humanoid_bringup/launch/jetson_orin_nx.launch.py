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


def _include_launch(
    package_name: str,
    launch_filename: str,
    condition,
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
        ),

        condition=condition,
    )


def generate_launch_description():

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

    enable_object_detection = (
        LaunchConfiguration(
            "enable_object_detection"
        )
    )


    realsense_group = GroupAction(
        actions=[

            LogInfo(
                msg=(
                    "[JETSON] Starting physical "
                    "Intel RealSense D435i"
                )
            ),

            _include_launch(
                package_name=(
                    "humanoid_realsense"
                ),

                launch_filename=(
                    "layer02_03_realsense.launch.py"
                ),

                condition=IfCondition(
                    enable_realsense
                ),
            ),
        ],

        condition=IfCondition(
            enable_realsense
        ),
    )


    lidar_group = GroupAction(
        actions=[

            LogInfo(
                msg=(
                    "[JETSON] Starting physical "
                    "SLAMTEC LPX-T1M4"
                )
            ),

            _include_launch(
                package_name=(
                    "humanoid_lidar"
                ),

                launch_filename=(
                    "layer02_04_lpx_t1.launch.py"
                ),

                condition=IfCondition(
                    enable_lidar
                ),
            ),
        ],

        condition=IfCondition(
            enable_lidar
        ),
    )


    object_detection_group = (
        GroupAction(
            actions=[

                LogInfo(
                    msg=(
                        "[JETSON] Starting YOLO "
                        "object detection"
                    )
                ),

                _include_launch(
                    package_name=(
                        "humanoid_perception"
                    ),

                    launch_filename=(
                        "object_detection.launch.py"
                    ),

                    condition=IfCondition(
                        enable_object_detection
                    ),
                ),
            ],

            condition=IfCondition(
                enable_object_detection
            ),
        )
    )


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
                "enable_object_detection",

                default_value="true",

                description=(
                    "Start YOLO object detection"
                ),
            ),


            LogInfo(
                msg=(
                    "========================================"
                )
            ),

            LogInfo(
                msg=(
                    " HUMANOID ROBOT - JETSON ORIN NX BRINGUP"
                )
            ),

            LogInfo(
                msg=(
                    " Role: PERCEPTION / AI / HIGH LOAD COMPUTE"
                )
            ),

            LogInfo(
                msg=(
                    " Physical sensor runtime"
                )
            ),

            LogInfo(
                msg=(
                    " No fake/virtual sensor fixtures"
                )
            ),

            LogInfo(
                msg=(
                    "========================================"
                )
            ),


            realsense_group,

            lidar_group,

            object_detection_group,
        ]
    )
