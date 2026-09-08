from glob import glob
import os

from setuptools import find_packages
from setuptools import setup


package_name = (
    "humanoid_bringup"
)


setup(
    name=package_name,

    version="0.1.0",

    packages=find_packages(),

    data_files=[
        (
            "share/ament_index/resource_index/packages",
            [
                "resource/"
                +
                package_name
            ],
        ),

        (
            "share/"
            +
            package_name,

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
        "Top-level bringup package "
        "for the Humanoid Robot"
    ),

    license=(
        "Apache-2.0"
    ),
)
