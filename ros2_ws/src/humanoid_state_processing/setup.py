from glob import glob
from setuptools import find_packages, setup


# ROS package name used for resource registration and installation paths.
package_name = "humanoid_state_processing"


setup(
    # Package identity must match package.xml exactly.
    name=package_name,
    version="0.1.0",

    # Install the Python module directory containing __init__.py.
    packages=find_packages(exclude=["test"]),

    # Install the ament resource marker and package manifest.
    #
    # Config and launch globs are intentionally included now. They may be
    # empty during this skeleton section and will begin installing files once
    # the runtime YAML and launch files are created in later sections.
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
            "share/" + package_name + "/config",
            glob("config/*.yaml"),
        ),
        (
            "share/" + package_name + "/launch",
            glob("launch/*.launch.py"),
        ),
    ],

    # No external PyPI dependency is installed here.
    # ROS and Ubuntu dependencies are declared in package.xml.
    install_requires=["setuptools"],
    zip_safe=True,

    maintainer="member1",
    maintainer_email="member1@todo.todo",

    description=(
        "Hardware-independent synchronized state processing "
        "for the ASIMOV v1 humanoid robot."
    ),

    license="Apache-2.0",

    tests_require=["pytest"],

    # Executable registration is intentionally empty in this skeleton.
    # humanoid_state_aggregator will be added only after its source file exists.
    entry_points={
        "console_scripts": [
            'humanoid_state_aggregator = humanoid_state_processing.humanoid_state_aggregator:main',
            "humanoid_state_to_joint_state = humanoid_state_processing.humanoid_state_to_joint_state:main",
            "test_humanoid_state_to_joint_state = humanoid_state_processing.test_humanoid_state_to_joint_state:main",
            "test_asimov_validated_tf_pipeline = humanoid_state_processing.test_asimov_validated_tf_pipeline:main",
            "validate_asimov_live_tf_pipeline = humanoid_state_processing.validate_asimov_live_tf_pipeline:main",
        ],
    },
)
