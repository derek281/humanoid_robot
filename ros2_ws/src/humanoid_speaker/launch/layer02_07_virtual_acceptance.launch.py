import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():

    package_share = get_package_share_directory(
        "humanoid_speaker"
    )

    speaker_config = os.path.join(
        package_share,
        "config",
        "speaker.yaml",
    )

    supervisor_config = os.path.join(
        package_share,
        "config",
        "speaker_supervisor.yaml",
    )

    fixture_config = os.path.join(
        package_share,
        "config",
        "speaker_virtual_fixture.yaml",
    )

    acceptance_config = os.path.join(
        package_share,
        "config",
        "speaker_acceptance.yaml",
    )

    return LaunchDescription(
        [
            Node(
                package="humanoid_speaker",
                executable="speaker_output",
                name="speaker_output",
                output="screen",
                parameters=[speaker_config],
            ),

            Node(
                package="humanoid_speaker",
                executable="speaker_supervisor",
                name="speaker_supervisor",
                output="screen",
                parameters=[supervisor_config],
            ),

            Node(
                package="humanoid_speaker",
                executable="speaker_virtual_fixture",
                name="speaker_virtual_fixture",
                output="screen",
                parameters=[fixture_config],
            ),

            Node(
                package="humanoid_speaker",
                executable="speaker_acceptance",
                name="speaker_acceptance",
                output="screen",
                parameters=[acceptance_config],
            ),
        ]
    )
