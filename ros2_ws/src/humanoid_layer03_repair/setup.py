from glob import glob
from setuptools import find_packages, setup

package_name = "humanoid_layer03_repair"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=("test",)),
    data_files=[
        (
            "share/ament_index/resource_index/packages",
            ["resource/" + package_name],
        ),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
        ("share/" + package_name + "/config", glob("config/*.yaml")),
        ("share/" + package_name + "/scripts", glob("scripts/*")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="Humanoid Robot Team",
    maintainer_email="maintainer@example.com",
    description=(
        "Compatibility repair overlay for Layers 03-01 through 03-04."
    ),
    license="Apache-2.0",
    entry_points={
        "console_scripts": [
            (
                "humanoid_state_aggregator = "
                "humanoid_layer03_repair.state_aggregator:main"
            ),
            (
                "humanoid_state_input_router = "
                "humanoid_layer03_repair.state_input_router:main"
            ),
            (
                "humanoid_state_to_joint_state = "
                "humanoid_layer03_repair.state_to_joint_state:main"
            ),
            (
                "humanoid_floating_base_estimator = "
                "humanoid_layer03_repair.floating_base_estimator:main"
            ),
            (
                "humanoid_odometry_publisher = "
                "humanoid_layer03_repair.odometry_publisher:main"
            ),
            (
                "humanoid_odom_tf_publisher = "
                "humanoid_layer03_repair.odom_tf_publisher:main"
            ),
            (
                "humanoid_pelvis_tf_publisher = "
                "humanoid_layer03_repair.pelvis_tf_publisher:main"
            ),
            (
                "humanoid_pipeline_watchdog = "
                "humanoid_layer03_repair.pipeline_watchdog:main"
            ),
            (
                "contact_state_builder_node = "
                "humanoid_layer03_repair.contact_state_builder:main"
            ),
        ],
    },
)
