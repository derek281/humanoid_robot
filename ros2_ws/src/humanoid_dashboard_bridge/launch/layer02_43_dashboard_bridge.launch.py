import os

from ament_index_python.packages import (
    get_package_share_directory,
)

from launch import LaunchDescription

from launch_ros.actions import Node


def generate_launch_description():

    package_share=(
        get_package_share_directory(
            "humanoid_dashboard_bridge"
        )
    )


    config_file=os.path.join(
        package_share,
        "config",
        "dashboard_bridge.yaml",
    )


    bridge=Node(

        package=(
            "humanoid_dashboard_bridge"
        ),

        executable=(
            "dashboard_bridge"
        ),

        name=(
            "humanoid_dashboard_bridge"
        ),

        output=(
            "screen"
        ),

        parameters=[
            config_file,
        ],
    )


    return LaunchDescription(
        [
            bridge,
        ]
    )
