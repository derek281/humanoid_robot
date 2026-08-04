import os
from glob import glob
from setuptools import find_packages, setup

package_name = "humanoid_state_processing"

setup(
    name=package_name,
    version="0.3.2",
    packages=find_packages(exclude=["test"]),
    data_files=[
        (
            os.path.join("share", package_name, "config"),
            glob("config/*.yaml"),
        ),        
        (
            "share/ament_index/resource_index/packages",
            [f"resource/{package_name}"],
        ),
        (f"share/{package_name}", ["package.xml"]),
        (f"share/{package_name}/launch", glob("launch/*.launch.py")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="ASIMOV Project",
    maintainer_email="maintainer@example.com",
    description=(
        "Validated HumanoidState to canonical JointState and "
        "articulated TF integration for Layer 03-02."
    ),
    license="Apache-2.0",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            (
                "humanoid_state_to_joint_state = "
                "humanoid_state_processing.humanoid_state_to_joint_state:main"
            ),
            (
                "test_humanoid_state_to_joint_state = "
                "humanoid_state_processing.test_humanoid_state_to_joint_state:main"
            ),
            (
                "test_asimov_validated_tf_pipeline = "
                "humanoid_state_processing.test_asimov_validated_tf_pipeline:main"
            ),
            (
                "validate_asimov_live_tf_pipeline = "
                "humanoid_state_processing.validate_asimov_live_tf_pipeline:main"
            ),
            (
                "humanoid_state_aggregator = "
                "humanoid_state_processing.humanoid_state_aggregator:main"
            ),
        ],
    },
)
