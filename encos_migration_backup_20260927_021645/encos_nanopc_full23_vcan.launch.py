from ament_index_python.packages import (
    get_package_share_directory,
)

from launch import LaunchDescription

from launch.actions import (
    IncludeLaunchDescription,
    LogInfo,
)

from launch.launch_description_sources import (
    PythonLaunchDescriptionSource,
)

import os


def generate_launch_description():

    base = os.path.join(
        get_package_share_directory(
            "encos_driver"
        ),
        "launch",
        "encos_nanopc_full23.launch.py",
    )

    return LaunchDescription([

        LogInfo(
            msg=(
                "[ENCOS] Full-23 EncosSystemInterface "
                "transport=vcan, buses=vcan0/vcan1"
            )
        ),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                base
            ),
            launch_arguments={
                "can0_interface": "vcan0",
                "can1_interface": "vcan1",
            }.items(),
        ),
    ])
