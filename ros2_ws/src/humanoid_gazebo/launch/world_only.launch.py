import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

def generate_launch_description():
    humanoid_gazebo_share = get_package_share_directory(
        'humanoid_gazebo'
    )

    gazebo_ros_share = get_package_share_directory(
        'gazebo_ros'
    )

    default_world = os.path.join(
        humanoid_gazebo_share,
        'worlds',
        'humanoid_slam_test.world',
    )

    gazebo_launch_file = os.path.join(
        gazebo_ros_share,
        'launch',
        'gazebo.launch.py',
    )

    world_argument = DeclareLaunchArgument(
        'world',
        default_value=default_world,
        description='Absolute path to the Gazebo world file.',
    )

    gui_argument = DeclareLaunchArgument(
        'gui',
        default_value='true',
        description='Start the Gazebo graphical client.',
    )

    verbose_argument = DeclareLaunchArgument(
        'verbose',
        default_value='true',
        description='Enable verbose Gazebo server output.',
    )

    pause_argument = DeclareLaunchArgument(
        'pause',
        default_value='false',
        description='Start Gazebo in a paused state.',
    )

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            gazebo_launch_file
        ),
        launch_arguments={
            'world': LaunchConfiguration('world'),
            'gui': LaunchConfiguration('gui'),
            'server': 'true',
            'verbose': LaunchConfiguration('verbose'),
            'pause': LaunchConfiguration('pause'),
            'server_required': 'true',
            'gui_required': 'true',
        }.items(),
    )

    return LaunchDescription([
        world_argument,
        gui_argument,
        verbose_argument,
        pause_argument,
        gazebo,
    ])
