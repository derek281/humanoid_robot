from pathlib import Path

from ament_index_python.packages import (
    get_package_share_directory,
)

from launch import LaunchDescription

from launch.actions import (
    DeclareLaunchArgument,
    GroupAction,
    IncludeLaunchDescription,
)

from launch.launch_description_sources import (
    PythonLaunchDescriptionSource,
)

from launch.substitutions import LaunchConfiguration

from launch_ros.actions import SetRemap


def generate_launch_description():

    workspace = Path(__file__).resolve().parents[1]

    default_config = (
        workspace
        / "config"
        / "realsense"
        / "d435i.yaml"
    )

    realsense_share = Path(
        get_package_share_directory("realsense2_camera")
    )

    official_launch = (
        realsense_share
        / "launch"
        / "rs_launch.py"
    )

    config_file = LaunchConfiguration("config_file")

    serial_no = LaunchConfiguration("serial_no")

    device_type = LaunchConfiguration("device_type")

    return LaunchDescription([

        DeclareLaunchArgument(
            "config_file",
            default_value=str(default_config),
        ),

        DeclareLaunchArgument(
            "serial_no",
            default_value="''",
        ),

        DeclareLaunchArgument(
            "device_type",
            default_value="d435i",
        ),

        GroupAction([

            SetRemap(
                src="/camera/depth/image_rect_raw",
                dst="/camera/depth/image_raw",
            ),

            SetRemap(
                src="/camera/depth/color/points",
                dst="/camera/depth/points",
            ),

            IncludeLaunchDescription(

                PythonLaunchDescriptionSource(
                    str(official_launch)
                ),

                launch_arguments={

                    "camera_name": "camera",

                    "camera_namespace": "",

                    "config_file": config_file,

                    "serial_no": serial_no,

                    "device_type": device_type,

                }.items(),
            ),
        ]),
    ])
