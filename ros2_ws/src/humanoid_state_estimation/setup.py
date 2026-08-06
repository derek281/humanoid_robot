from glob import glob

from setuptools import find_packages, setup


# This setup.py defines the ROS 2 package installation contract for
# humanoid_state_estimation. The file is syntactically valid and ready
# for package build and installation.
package_name = "humanoid_state_estimation"


setup(
    name=package_name,
    version="0.1.0",
    # Automatically locate Python packages in this directory, excluding
    # the local test package from distribution.
    packages=find_packages(
        exclude=[
            "test",
        ]
    ),
    # Data files required by ROS 2 ament packages and package discovery.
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
            "share/" + package_name + "/config",
            glob(
                "config/*.yaml"
            ),
        ),
        (
            "share/" + package_name + "/launch",
            glob(
                "launch/*.launch.py"
            ),
        ),
    ],
    # Install-time dependencies required by the package.
    install_requires=[
        "setuptools",
    ],
    zip_safe=True,
    # Maintainer and package metadata used by packaging tools.
    maintainer="member1",
    maintainer_email="member1@example.com",
    description=(
        "Minimal humanoid floating-base estimation, "
        "odometry, and root TF publication."
    ),
    license="Apache-2.0",
    # Development test requirements.
    tests_require=[
        "pytest",
    ],
    # Console entry points that expose ROS 2 node entry functions.
    entry_points={
        "console_scripts": [
            (
                "humanoid_floating_base_estimator = "
                "humanoid_state_estimation."
                "humanoid_floating_base_estimator:main"
            ),
            (
                "humanoid_odometry_publisher = "
                "humanoid_state_estimation."
                "humanoid_odometry_publisher:main"
            ),
            (
                "humanoid_odom_tf_publisher = "
                "humanoid_state_estimation."
                "humanoid_odom_tf_publisher:main"
            ),
            (
                "humanoid_pelvis_tf_publisher = "
                "humanoid_state_estimation."
                "humanoid_pelvis_tf_publisher:main"
            ),
            (
                "humanoid_state_input_router = "
                "humanoid_state_estimation."
                "humanoid_state_input_router:main"
            ),
            (
                "humanoid_pipeline_watchdog = "
                "humanoid_state_estimation."
                "humanoid_pipeline_watchdog:main"
            ),
        ],
    },
)
