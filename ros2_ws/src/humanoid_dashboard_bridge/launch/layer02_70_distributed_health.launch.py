import os

from ament_index_python.packages import (
    get_package_share_directory,
)

from launch import LaunchDescription

from launch_ros.actions import Node


def fixture(
    executable,
    name,
):

    return Node(
        package="humanoid_dashboard_bridge",
        executable=executable,
        name=name,
        output="screen",
        parameters=[
            {
                "physical_output":
                    False,
            }
        ],
    )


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


    return LaunchDescription(
        [

            fixture(
                "dashboard_virtual_service_fixture",
                "dashboard_virtual_service_fixture",
            ),

            fixture(
                "dashboard_virtual_topic_fixture",
                "dashboard_virtual_topic_fixture",
            ),

            fixture(
                "dashboard_virtual_action_fixture",
                "dashboard_virtual_action_fixture",
            ),

            fixture(
                "dashboard_virtual_diagnostics_fixture",
                "dashboard_virtual_diagnostics_fixture",
            ),

            fixture(
                "dashboard_virtual_joint_state_fixture",
                "dashboard_virtual_joint_state_fixture",
            ),

            fixture(
                "dashboard_virtual_ros2_control_state_fixture",
                "dashboard_virtual_ros2_control_state_fixture",
            ),

            fixture(
                "dashboard_virtual_ros2_control_command_sink",
                "dashboard_virtual_ros2_control_command_sink",
            ),

            fixture(
                "dashboard_virtual_safety_admission_fixture",
                "dashboard_virtual_safety_admission_fixture",
            ),

            fixture(
                "dashboard_virtual_walking_sink",
                "dashboard_virtual_walking_sink",
            ),

            fixture(
                "dashboard_virtual_joystick_sink",
                "dashboard_virtual_joystick_sink",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_virtual_realsense_fixture",
                name="dashboard_virtual_realsense_fixture",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_realsense_rgb_snapshot",
                name="dashboard_realsense_rgb_snapshot",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_realsense_depth_snapshot",
                name="dashboard_realsense_depth_snapshot",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_virtual_lidar_fixture",
                name="dashboard_virtual_lidar_fixture",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_lidar_snapshot_bridge",
                name="dashboard_lidar_snapshot_bridge",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_virtual_imu_fixture",
                name="dashboard_virtual_imu_fixture",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_imu_snapshot_bridge",
                name="dashboard_imu_snapshot_bridge",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_virtual_microphone_fixture",
                name="dashboard_virtual_microphone_fixture",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_microphone_snapshot_bridge",
                name="dashboard_microphone_snapshot_bridge",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_virtual_speaker_fixture",
                name="dashboard_virtual_speaker_fixture",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_speaker_snapshot_bridge",
                name="dashboard_speaker_snapshot_bridge",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_virtual_bms_fixture",
                name="dashboard_virtual_bms_fixture",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_bms_snapshot_bridge",
                name="dashboard_bms_snapshot_bridge",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_virtual_nanopc_compute_fixture",
                name="dashboard_virtual_nanopc_compute_fixture",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_nanopc_compute_snapshot_bridge",
                name="dashboard_nanopc_compute_snapshot_bridge",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_virtual_jetson_compute_fixture",
                name="dashboard_virtual_jetson_compute_fixture",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_jetson_compute_snapshot_bridge",
                name="dashboard_jetson_compute_snapshot_bridge",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_virtual_network_health_fixture",
                name="dashboard_virtual_network_health_fixture",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_distributed_health_aggregator",
                name="dashboard_distributed_health_aggregator",
                output="screen",
            ),

            Node(
                package="humanoid_dashboard_bridge",
                executable="dashboard_distributed_health_snapshot_bridge",
                name="dashboard_distributed_health_snapshot_bridge",
                output="screen",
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
    )
