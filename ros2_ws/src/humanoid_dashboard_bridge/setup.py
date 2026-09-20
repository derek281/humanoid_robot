from glob import glob
import os

from setuptools import find_packages
from setuptools import setup


package_name = (
    "humanoid_dashboard_bridge"
)


setup(
    name=package_name,

    version="0.1.0",

    packages=find_packages(
        exclude=[
            "test",
        ],
    ),

    data_files=[
        (
            "share/ament_index/resource_index/packages",
            [
                "resource/"
                + package_name
            ],
        ),

        (
            "share/"
            + package_name,

            [
                "package.xml"
            ],
        ),

        (
            os.path.join(
                "share",
                package_name,
                "launch",
            ),

            glob(
                "launch/*.launch.py"
            ),
        ),

        (
            os.path.join(
                "share",
                package_name,
                "config",
            ),

            glob(
                "config/*.yaml"
            ),
        ),
    ],

    install_requires=[
        "setuptools",
    ],

    zip_safe=True,

    maintainer=(
        "Humanoid Robot Development Team"
    ),

    maintainer_email=(
        "dev@example.invalid"
    ),

    description=(
        "ROS 2 dashboard bridge foundation "
        "for the humanoid robot"
    ),

    license=(
        "Apache-2.0"
    ),

    entry_points={

        "console_scripts": [
            "dashboard_dynamic_joint_state_http_forwarder = humanoid_dashboard_bridge.dynamic_joint_state_http_forwarder:main",
            'dashboard_calibration_bridge = humanoid_dashboard_bridge.calibration_dashboard_bridge:main',
            'dashboard_calibration_bridge_self_test = humanoid_dashboard_bridge.calibration_dashboard_bridge_self_test:main',
            'dashboard_robot_state_snapshot_bridge = humanoid_dashboard_bridge.robot_state_snapshot_bridge:main',
            'dashboard_thermal_status_snapshot_bridge = humanoid_dashboard_bridge.thermal_status_snapshot_bridge:main',
            'dashboard_publish_rate_snapshot_bridge = humanoid_dashboard_bridge.publish_rate_snapshot_bridge:main',
            'dashboard_distributed_health_snapshot_bridge = humanoid_dashboard_bridge.distributed_health_snapshot_bridge:main',
            'dashboard_distributed_health_aggregator = humanoid_dashboard_bridge.distributed_health_aggregator:main',
            'dashboard_virtual_network_health_fixture = humanoid_dashboard_bridge.virtual_network_health_fixture:main',
            'dashboard_jetson_compute_snapshot_bridge = humanoid_dashboard_bridge.jetson_compute_snapshot_bridge:main',
            'dashboard_virtual_jetson_compute_fixture = humanoid_dashboard_bridge.virtual_jetson_compute_fixture:main',
            'dashboard_nanopc_compute_snapshot_bridge = humanoid_dashboard_bridge.nanopc_compute_snapshot_bridge:main',
            'dashboard_virtual_nanopc_compute_fixture = humanoid_dashboard_bridge.virtual_nanopc_compute_fixture:main',
            'dashboard_bms_snapshot_bridge = humanoid_dashboard_bridge.bms_snapshot_bridge:main',
            'dashboard_virtual_bms_fixture = humanoid_dashboard_bridge.virtual_bms_fixture:main',
            'dashboard_speaker_snapshot_bridge = humanoid_dashboard_bridge.speaker_snapshot_bridge:main',
            'dashboard_virtual_speaker_fixture = humanoid_dashboard_bridge.virtual_speaker_fixture:main',
            'dashboard_microphone_snapshot_bridge = humanoid_dashboard_bridge.microphone_snapshot_bridge:main',
            'dashboard_virtual_microphone_fixture = humanoid_dashboard_bridge.virtual_microphone_fixture:main',
            'dashboard_imu_snapshot_bridge = humanoid_dashboard_bridge.imu_snapshot_bridge:main',
            'dashboard_virtual_imu_fixture = humanoid_dashboard_bridge.virtual_imu_fixture:main',
            'dashboard_lidar_snapshot_bridge = humanoid_dashboard_bridge.lidar_snapshot_bridge:main',
            'dashboard_virtual_lidar_fixture = humanoid_dashboard_bridge.virtual_lidar_fixture:main',
            'dashboard_realsense_depth_snapshot = humanoid_dashboard_bridge.realsense_depth_snapshot:main',
            'dashboard_realsense_rgb_snapshot = humanoid_dashboard_bridge.realsense_rgb_snapshot:main',
            'dashboard_perception_snapshot_bridge = humanoid_dashboard_bridge.perception_snapshot_bridge:main',
            'dashboard_perception_debug_snapshot_bridge = humanoid_dashboard_bridge.perception_debug_snapshot_bridge:main',
            'dashboard_virtual_realsense_fixture = humanoid_dashboard_bridge.virtual_realsense_fixture:main',
            "dashboard_virtual_joystick_sink = "
            "humanoid_dashboard_bridge."
            "virtual_joystick_sink:main",
            "dashboard_virtual_walking_sink = "
            "humanoid_dashboard_bridge."
            "virtual_walking_sink:main",
            "dashboard_joint_state_http_forwarder = "
            "humanoid_dashboard_bridge."
            "joint_state_http_forwarder:main",

            "dashboard_position_trajectory_client = "
            "humanoid_dashboard_bridge."
            "position_trajectory_client:main",
            'dashboard_position_action_state_http_forwarder = humanoid_dashboard_bridge.position_action_state_http_forwarder:main',

            (
                "dashboard_bridge = "
                "humanoid_dashboard_bridge."
                "bridge_node:main"
            ),

            "dashboard_virtual_topic_fixture = "
            "humanoid_dashboard_bridge."
            "virtual_topic_fixture:main",
            "dashboard_virtual_service_fixture = "
            "humanoid_dashboard_bridge."
            "virtual_service_fixture:main",
            "dashboard_virtual_action_fixture = "
            "humanoid_dashboard_bridge."
            "virtual_action_fixture:main",
            "dashboard_virtual_diagnostics_fixture = "
            "humanoid_dashboard_bridge."
            "virtual_diagnostics_fixture:main",
            "dashboard_virtual_joint_state_fixture = "
            "humanoid_dashboard_bridge."
            "virtual_joint_state_fixture:main",
            "dashboard_virtual_ros2_control_state_fixture = "
            "humanoid_dashboard_bridge."
            "virtual_ros2_control_state_fixture:main",
            "dashboard_virtual_ros2_control_command_sink = "
            "humanoid_dashboard_bridge."
            "virtual_ros2_control_command_sink:main",
            "dashboard_virtual_safety_admission_fixture = "
            "humanoid_dashboard_bridge."
            "virtual_safety_admission_fixture:main",
        ],

    },
)
