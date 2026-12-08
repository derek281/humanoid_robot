from glob import glob
import os

from setuptools import find_packages
from setuptools import setup


package_name = "humanoid_control"


setup(
    name=package_name,
    version="0.1.0",

    packages=find_packages(
        exclude=[
            "test",
        ]
    ),

    data_files=[
        (
            'share/' + package_name + '/config',
            [
            'config/standing_position_balance_contract.yaml',
            'config/standing_position_balance.yaml',
            ],
        ),
        (
            "share/ament_index/resource_index/packages",
            [
                "resource/" + package_name,
            ],
        ),

        (
            os.path.join(
                "share",
                package_name,
            ),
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
            glob("config/*.yaml"),
        ),

        (
            os.path.join(
                "share",
                package_name,
                "launch",
            ),
            glob("launch/*.launch.py"),
        ),
    ],

    install_requires=[
        "setuptools",
    ],

    zip_safe=True,

    maintainer="member1",
    maintainer_email="member1@example.com",

    description=(
        "ASIMOV v1 whole-body control, balance-state estimation, "
        "and rigid-body model infrastructure."
    ),

    license="Apache-2.0",

    tests_require=[
        "pytest",
    ],

    entry_points={
        "console_scripts": [
            "hand_controller_node = humanoid_control.hand_controller_node:main",
            "walking_controller_node = humanoid_control.walking_controller_node:main",
            "wbc_runtime_state_adapter_node = humanoid_control.wbc_runtime_state_adapter_node:main",
            "wbc_mujoco_standing_validation_node = humanoid_control.wbc_mujoco_standing_validation_node:main",
            "wbc_mujoco_standing_validation_stream_node = humanoid_control.wbc_mujoco_standing_validation_stream_node:main",
            "wbc_candidate_output_node = humanoid_control.wbc_candidate_output_node:main",
            "kinematic_com_estimator_node = humanoid_control.kinematic_com_estimator_node:main",
            "odom_com_fusion_node = humanoid_control.odom_com_fusion_node:main",
            "support_polygon_estimator = humanoid_control.support_polygon_estimator:main",
            'stand_pose_node = humanoid_control.stand_pose_node:main',
            'standing_ankle_balance_node = humanoid_control.standing_ankle_balance_node:main',
            'standing_position_balance_node = humanoid_control.standing_position_balance_node:main',
            'humanoid_position_reference_coordinator = humanoid_control.position_reference_coordinator:main',
            "single_joint_impedance_test_node = humanoid_control.single_joint_impedance_test_node:main",
            "dual_elbow_impedance_test_node = humanoid_control.dual_elbow_impedance_test_node:main",
            'joint_impedance_tuner_node = humanoid_control.joint_impedance_tuner_node:main',
        ],
    },
)
