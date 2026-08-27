#!/usr/bin/env python3
"""Production/backend-neutral launch for Layer 02-03 RealSense camera driver."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node, SetRemap
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    pkg_share = get_package_share_directory('humanoid_realsense')
    rs_share = get_package_share_directory('realsense2_camera')

    default_driver_config = os.path.join(
        pkg_share, 'config', 'realsense_driver.yaml'
    )
    default_supervisor_config = os.path.join(
        pkg_share, 'config', 'realsense_supervisor.yaml'
    )
    upstream_launch = os.path.join(
        rs_share, 'launch', 'rs_launch.py'
    )

    serial_no = LaunchConfiguration('serial_no')
    device_type = LaunchConfiguration('device_type')
    usb_port_id = LaunchConfiguration('usb_port_id')

    driver_config = LaunchConfiguration('driver_config')
    supervisor_config = LaunchConfiguration('supervisor_config')

    initial_reset = LaunchConfiguration('initial_reset')

    enable_pointcloud = LaunchConfiguration('enable_pointcloud')
    enable_imu = LaunchConfiguration('enable_imu')
    imu_method = LaunchConfiguration('unite_imu_method')

    rosbag_filename = LaunchConfiguration('rosbag_filename')
    rosbag_loop = LaunchConfiguration('rosbag_loop')

    # Keep camera_name="camera" with an empty namespace.
    #
    # This produces:
    #   /camera/color/...
    #   /camera/depth/...
    #   /camera/hw_reset
    #
    # Vendor-specific topic names are remapped to the
    # backend-neutral humanoid Layer 02-03 contract.
    camera_group = GroupAction([
        SetRemap(
            src='/camera/depth/image_rect_raw',
            dst='/camera/depth/image_raw',
        ),
        SetRemap(
            src='/camera/depth/color/points',
            dst='/camera/depth/points',
        ),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(upstream_launch),
            launch_arguments={
                'camera_namespace': '',
                'camera_name': 'camera',

                'config_file': driver_config,

                'serial_no': serial_no,
                'device_type': device_type,
                'usb_port_id': usb_port_id,

                'initial_reset': initial_reset,

                'pointcloud.enable': enable_pointcloud,

                'enable_gyro': enable_imu,
                'enable_accel': enable_imu,
                'unite_imu_method': imu_method,

                # librealsense virtual-device playback.
                'rosbag_filename': rosbag_filename,
                'rosbag_loop': rosbag_loop,
            }.items(),
        ),
    ])

    supervisor = Node(
        package='humanoid_realsense',
        executable='realsense_supervisor_node',
        name='realsense_supervisor_node',
        output='screen',
        parameters=[
            supervisor_config,
            {
                'require_pointcloud': ParameterValue(
                    enable_pointcloud,
                    value_type=bool,
                ),
                'require_imu': ParameterValue(
                    enable_imu,
                    value_type=bool,
                ),
            },
        ],
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'serial_no',
            default_value='',
            description='Physical RealSense serial number.',
        ),

        DeclareLaunchArgument(
            'device_type',
            default_value='',
            description='Optional physical RealSense device type selector.',
        ),

        DeclareLaunchArgument(
            'usb_port_id',
            default_value='',
            description='Optional physical USB port selector.',
        ),

        DeclareLaunchArgument(
            'driver_config',
            default_value=default_driver_config,
            description='RealSense driver YAML configuration.',
        ),

        DeclareLaunchArgument(
            'supervisor_config',
            default_value=default_supervisor_config,
            description='Layer 02-03 supervisor YAML configuration.',
        ),

        DeclareLaunchArgument(
            'initial_reset',
            default_value='false',
            description='Reset a physical device before streaming.',
        ),

        DeclareLaunchArgument(
            'enable_pointcloud',
            default_value='false',
            description='Enable PointCloud2 and require it in supervision.',
        ),

        DeclareLaunchArgument(
            'enable_imu',
            default_value='false',
            description='Enable camera IMU as auxiliary Layer 02-03 data.',
        ),

        DeclareLaunchArgument(
            'unite_imu_method',
            default_value='2',
            description='0 none, 1 copy accel, 2 linear interpolation.',
        ),

        DeclareLaunchArgument(
            'rosbag_filename',
            default_value="''",
            description='RealSense SDK recording used as a virtual device.',
        ),

        DeclareLaunchArgument(
            'rosbag_loop',
            default_value='false',
            description='Loop RealSense virtual-device playback.',
        ),

        camera_group,
        supervisor,
    ])
