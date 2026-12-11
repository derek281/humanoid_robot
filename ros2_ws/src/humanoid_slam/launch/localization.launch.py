"""Localize on a saved occupancy map using the humanoid LiDAR and odometry."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    """Start the Nav2 map server and AMCL with managed lifecycle transitions."""
    nav2_launch = PathJoinSubstitution([
        FindPackageShare('nav2_bringup'), 'launch', 'localization_launch.py',
    ])
    default_params = PathJoinSubstitution([
        FindPackageShare('humanoid_slam'), 'config', 'amcl_localization.yaml',
    ])

    return LaunchDescription([
        DeclareLaunchArgument('map', description='Absolute path to a saved occupancy map YAML'),
        DeclareLaunchArgument('use_sim_time', default_value='false'),
        DeclareLaunchArgument('params_file', default_value=default_params),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(nav2_launch),
            launch_arguments={
                'map': LaunchConfiguration('map'),
                'use_sim_time': LaunchConfiguration('use_sim_time'),
                'params_file': LaunchConfiguration('params_file'),
                'autostart': 'true',
                'use_composition': 'False',
            }.items(),
        ),
    ])
