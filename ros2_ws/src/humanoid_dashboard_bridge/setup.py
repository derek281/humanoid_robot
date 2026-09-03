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
        ],

    },
)
