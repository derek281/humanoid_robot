import os

from ament_index_python.packages import (
    get_package_share_directory,
)

from launch import LaunchDescription

from launch_ros.actions import Node


def generate_launch_description():

    share=(
        get_package_share_directory(
            "humanoid_dashboard_bridge"
        )
    )

    config=os.path.join(
        share,
        "config",
        "dashboard_bridge.yaml",
    )


    nodes=[

        Node(
            package="humanoid_dashboard_bridge",
            executable="dashboard_virtual_service_fixture",
            name="dashboard_virtual_service_fixture",
            output="screen",
            parameters=[
                {
                    "physical_output":
                        False,
                }
            ],
        ),

        Node(
            package="humanoid_dashboard_bridge",
            executable="dashboard_virtual_topic_fixture",
            name="dashboard_virtual_topic_fixture",
            output="screen",
            parameters=[
                {
                    "physical_output":
                        False,
                }
            ],
        ),

        Node(
            package="humanoid_dashboard_bridge",
            executable="dashboard_virtual_action_fixture",
            name="dashboard_virtual_action_fixture",
            output="screen",
            parameters=[
                {
                    "physical_output":
                        False,
                }
            ],
        ),

        Node(
            package="humanoid_dashboard_bridge",
            executable="dashboard_virtual_diagnostics_fixture",
            name="dashboard_virtual_diagnostics_fixture",
            output="screen",
            parameters=[
                {
                    "physical_output":
                        False,
                }
            ],
        ),

        Node(
            package="humanoid_dashboard_bridge",
            executable="dashboard_bridge",
            name="humanoid_dashboard_bridge",
            output="screen",
            parameters=[
                config,
            ],
        ),
    ]


    return LaunchDescription(
        nodes
    )
