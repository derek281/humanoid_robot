from setuptools import find_packages
from setuptools import setup


package_name = "humanoid_motion_library"


setup(
    name=package_name,

    version="0.1.0",

    packages=find_packages(
        exclude=["test"]
    ),

    data_files=[
        (
            "share/ament_index/resource_index/packages",
            ["resource/" + package_name],
        ),

        (
            "share/" + package_name,
            ["package.xml"],
        ),
    ],

    install_requires=[
        "setuptools",
    ],

    zip_safe=True,

    maintainer="Robot Development Team",

    maintainer_email="robot@example.com",

    description=(
        "NanoPC authoritative humanoid "
        "pose/action motion library"
    ),

    license="Proprietary",

    entry_points={
        "console_scripts": [
            (
                "motion_library_server = "
                "humanoid_motion_library."
                "motion_library_server:main"
            ),
            (
                "motion_action_executor = "
                "humanoid_motion_library."
                "action_executor:main"
            ),
        ],
    },
)
