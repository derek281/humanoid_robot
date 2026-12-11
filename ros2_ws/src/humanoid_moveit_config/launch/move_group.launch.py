"""Start the ASIMOV arm motion planner with the canonical robot description."""

from copy import deepcopy
from pathlib import Path
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
import xacro


def planning_description():
    """Attach fixed IK tips at the centers of the movable, state-only wrists."""
    description = Path(get_package_share_directory('humanoid_description'))
    urdf = description / 'urdf' / 'asimov' / 'asimov.urdf.xacro'
    robot = ET.fromstring(xacro.process_file(str(urdf)).toxml())
    for side in ('left', 'right'):
        wrist = robot.find(f"joint[@name='{side}_wrist_yaw_joint']")
        tip = f'{side}_wrist_center'
        ET.SubElement(robot, 'link', {'name': tip})
        joint = ET.SubElement(robot, 'joint', {'name': f'{tip}_joint', 'type': 'fixed'})
        joint.append(deepcopy(wrist.find('origin')))
        joint.append(deepcopy(wrist.find('parent')))
        ET.SubElement(joint, 'child', {'link': tip})
    return ET.tostring(robot, encoding='unicode')


def generate_launch_description():
    """Expose joint-space and position-goal planning through MoveIt."""
    config = Path(get_package_share_directory('humanoid_moveit_config')) / 'config'
    use_sim_time = ParameterValue(LaunchConfiguration('use_sim_time'), value_type=bool)
    joint_states_topic = LaunchConfiguration('joint_states_topic')
    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='false'),
        DeclareLaunchArgument('joint_states_topic', default_value='/joint_states'),
        DeclareLaunchArgument(
            'demo_joint_states', default_value='false',
            description='Publish a stationary demo pose when running without a robot or simulator',
        ),
        Node(
            package='moveit_ros_move_group',
            executable='move_group',
            name='move_group',
            output='screen',
            parameters=[
                str(config / 'move_group.yaml'),
                {
                    'use_sim_time': use_sim_time,
                    'robot_description': planning_description(),
                    'robot_description_semantic': (config / 'asimov.srdf').read_text(),
                },
            ],
            remappings=[
                ('joint_states', joint_states_topic),
                ('/robot_description', '/moveit/robot_description'),
                ('/robot_description_semantic', '/moveit/robot_description_semantic'),
            ],
        ),
        Node(
            package='joint_state_publisher',
            executable='joint_state_publisher',
            name='moveit_demo_joint_states',
            condition=IfCondition(LaunchConfiguration('demo_joint_states')),
            parameters=[{
                'use_sim_time': use_sim_time,
                'zeros': {
                    'left_shoulder_roll_joint': -0.18,
                    'right_shoulder_roll_joint': 0.18,
                    'left_elbow_joint': 0.15,
                    'right_elbow_joint': -0.15,
                },
            }],
            remappings=[
                ('joint_states', joint_states_topic),
                ('robot_description', '/moveit/robot_description'),
            ],
        ),
    ])
