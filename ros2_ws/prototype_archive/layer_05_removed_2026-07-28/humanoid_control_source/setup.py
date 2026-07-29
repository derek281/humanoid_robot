"""Python package installation configuration for humanoid_control."""

from glob import glob
import os

from setuptools import find_packages, setup


package_name = "humanoid_control"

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
            "share/" + package_name,
            ["package.xml"],
        ),
        (
            os.path.join("share", package_name, "config"),
            glob("config/*.yaml"),
        ),
        (
            os.path.join("share", package_name, "launch"),
            glob("launch/*.launch.py"),
        ),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="member1",
    maintainer_email="member1@todo.todo",
    description=(
        "High-level state aggregation, standing, balance, and gait "
        "control for the ASIMO v1 humanoid."
    ),
    license="Apache-2.0",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            'kinematic_com_estimator = humanoid_control.kinematic_com_estimator:main',
            'support_polygon_estimator = humanoid_control.support_polygon_estimator:main',
            'dynamic_stability_estimator = humanoid_control.dynamic_stability_estimator:main',
            'standing_reference_generator = humanoid_control.standing_reference_generator:main',
            'standing_balance_controller = humanoid_control.standing_balance_controller:main',
            'standing_command_gate = humanoid_control.standing_command_gate:main',
            (
                "humanoid_state_aggregator = "
                "humanoid_control.humanoid_state_aggregator:main"
            ),
            (
                "pelvis_imu_estimator = "
                "humanoid_control.pelvis_imu_estimator:main"
            ),
            (
                "contact_state_estimator = "
                "humanoid_control.contact_state_estimator:main"
            ),
                'nominal_posture_hold_controller = humanoid_control.nominal_posture_hold_controller:main',
                'fixed_foot_balance_reference_controller = humanoid_control.fixed_foot_balance_reference_controller:main',
        ],
    },
)
