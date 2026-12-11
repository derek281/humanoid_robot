"""Plan arm motion from the canonical MuJoCo runtime's measured joint state."""

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    """Connect the raw simulation joint states to MoveIt's relative joint coordinates."""
    relative_states = '/moveit/joint_states'
    return LaunchDescription([
        Node(
            package='humanoid_moveit_config',
            executable='mujoco_joint_state_reference',
            output='screen',
            remappings=[
                ('joint_states_absolute', '/joint_states'),
                ('joint_states_relative', relative_states),
            ],
        ),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution([
                FindPackageShare('humanoid_moveit_config'), 'launch', 'move_group.launch.py',
            ])),
            launch_arguments={
                'joint_states_topic': relative_states,
                'use_sim_time': 'true',
            }.items(),
        ),
    ])
