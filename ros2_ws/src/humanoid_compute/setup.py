from glob import glob
import os

from setuptools import (
    find_packages,
    setup,
)


package_name = "humanoid_compute"


setup(
    name=package_name,
    version="0.1.0",

    packages=find_packages(
        exclude=["test"],
    ),

    data_files=[
        (
            "share/ament_index/resource_index/packages",
            [
                "resource/" + package_name,
            ],
        ),

        (
            "share/" + package_name,
            [
                "package.xml",
            ],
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
    ],

    install_requires=[
        "setuptools",
    ],

    zip_safe=True,

    maintainer="member1",

    maintainer_email=(
        "member1@example.com"
    ),

    description=(
        "Humanoid robot distributed compute telemetry"
    ),

    license="Apache-2.0",

    tests_require=[
        "pytest",
    ],

    entry_points={
        "console_scripts": [

            (
                "jetson_compute_monitor = "
                "humanoid_compute."
                "jetson_compute_monitor:main"
            ),

            (
                "nanopc_compute_monitor = "
                "humanoid_compute."
                "nanopc_compute_monitor:main"
            ),

        ],
    },
)
