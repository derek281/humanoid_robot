from glob import glob
import os

from setuptools import find_packages
from setuptools import setup


package_name = "humanoid_safety"


setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        (
            "share/ament_index/resource_index/packages",
            ["resource/" + package_name],
        ),
        (
            os.path.join("share", package_name),
            ["package.xml"],
        ),
        (
            os.path.join("share", package_name, "launch"),
            glob("launch/*.launch.py"),
        ),
        (
            os.path.join("share", package_name, "config"),
            glob("config/*.yaml"),
        ),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="Robot Development Team",
    maintainer_email="robot-development@example.com",
    description=(
        "Safety supervision and command authorization "
        "for the ASIMOV humanoid."
    ),
    license="Apache-2.0",
    entry_points={
        "console_scripts": [
            (
                'command_safety_gate_node = humanoid_safety.command_safety_gate_node:main',
            'position_trajectory_safety_gate_node = humanoid_safety.position_trajectory_safety_gate_node:main',
                'joint_limit_checker_node = humanoid_safety.joint_limit_checker_node:main',
                'effort_limit_checker_node = humanoid_safety.effort_limit_checker_node:main',
                'fake_thermal_sensor_node = humanoid_safety.fake_thermal_sensor_node:main', # for testing only
                "fake_estop_hardware_node = humanoid_safety.fake_estop_hardware_node:main", # for testing only
                "thermal_safety_node = humanoid_safety.thermal_safety_node:main",
                "estop_supervisor_node = humanoid_safety.estop_supervisor_node:main",
            ),
        ],
    },
)
