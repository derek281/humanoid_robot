"""Installation configuration for the humanoid_mujoco ROS 2 package."""

from glob import glob
import os

from setuptools import find_packages, setup


package_name = "humanoid_mujoco"


setup(
    name=package_name,
    version="0.1.0",

    packages=find_packages(
        exclude=["test"],
    ),

    data_files=[
        (
            "share/" + package_name + "/models",
            [
                "models/asimo.rar",
            ],
        ),
        (
            "share/" + package_name + "/models/asimo",
            [
                "models/asimo/CANONICAL_SCENE_POLICY.md",
                "models/asimo/README.md",
            ],
        ),
        (
            "share/" + package_name + "/models/asimo/assets/meshes",
            [
                "models/asimo/assets/meshes/IMU_ORIGIN.STL",
                "models/asimo/assets/meshes/LEFT_ANKLE_A.STL",
                "models/asimo/assets/meshes/LEFT_ANKLE_B.STL",
                "models/asimo/assets/meshes/LEFT_ELBOW.STL",
                "models/asimo/assets/meshes/LEFT_HIP_PITCH.STL",
                "models/asimo/assets/meshes/LEFT_HIP_ROLL.STL",
                "models/asimo/assets/meshes/LEFT_HIP_YAW.STL",
                "models/asimo/assets/meshes/LEFT_KNEE.STL",
                "models/asimo/assets/meshes/LEFT_SHOULDER_PITCH.STL",
                "models/asimo/assets/meshes/LEFT_SHOULDER_ROLL.STL",
                "models/asimo/assets/meshes/LEFT_SHOULDER_YAW.STL",
                "models/asimo/assets/meshes/LEFT_TOE.STL",
                "models/asimo/assets/meshes/LEFT_WRIST_YAW.STL",
                "models/asimo/assets/meshes/NECK_PITCH.STL",
                "models/asimo/assets/meshes/NECK_YAW.STL",
                "models/asimo/assets/meshes/RIGHT_ANKLE_A.STL",
                "models/asimo/assets/meshes/RIGHT_ANKLE_B.STL",
                "models/asimo/assets/meshes/RIGHT_ELBOW.STL",
                "models/asimo/assets/meshes/RIGHT_HIP_PITCH.STL",
                "models/asimo/assets/meshes/RIGHT_HIP_ROLL.STL",
                "models/asimo/assets/meshes/RIGHT_HIP_YAW.STL",
                "models/asimo/assets/meshes/RIGHT_KNEE.STL",
                "models/asimo/assets/meshes/RIGHT_SHOULDER_PITCH.STL",
                "models/asimo/assets/meshes/RIGHT_SHOULDER_ROLL.STL",
                "models/asimo/assets/meshes/RIGHT_SHOULDER_YAW.STL",
                "models/asimo/assets/meshes/RIGHT_TOE.STL",
                "models/asimo/assets/meshes/RIGHT_WRIST_YAW.STL",
                "models/asimo/assets/meshes/WAIST_YAW.STL",
            ],
        ),
        (
            "share/" + package_name + "/models/asimo/xmls",
            [
                "models/asimo/xmls/asimov.xml",
                "models/asimo/xmls/asimov_fixed_base_regression.xml",
                "models/asimo/xmls/asimov_integration.xml",
                "models/asimo/xmls/asimov_integration_fixture.xml",
                "models/asimo/xmls/asimov_integration_position.xml",
            ],
        ),
        (
            "share/"
            + package_name
            + "/models/manifests/asimo_source/20260721_112311",
            [
                "models/manifests/asimo_source/"
                "20260721_112311/asimo.rar.sha256",
                "models/manifests/asimo_source/"
                "20260721_112311/asimo_archive_stat_before.txt",
            ],
        ),
        (
            "share/"
            + package_name
            + "/models/manifests/asimo_source/20260721_112721",
            [
                "models/manifests/asimo_source/"
                "20260721_112721/asimov.xml.sha256",
                "models/manifests/asimo_source/"
                "20260721_112721/extracted_source_files.sha256",
                "models/manifests/asimo_source/"
                "20260721_112721/extraction_metadata.txt",
                "models/manifests/asimo_source/"
                "20260721_112721/extraction_output.txt",
                "models/manifests/asimo_source/"
                "20260721_112721/extraction_tool_version.txt",
                "models/manifests/asimo_source/"
                "20260721_112721/mesh_filenames.txt",
            ],
        ),
        (
            "share/" + package_name + "/urdf",
            [
                "urdf/asimov_mujoco_control.urdf.xacro",
                "urdf/"
                "asimov_mujoco_control.urdf.xacro."
                "before_odom_repair_20260722_142733",
                "urdf/"
                "asimov_mujoco_control.urdf.xacro."
                "before_wrist_state_repair_20260723_173154",
                "urdf/asimov_mujoco_control_sensors.urdf.xacro",
                "urdf/asimov_mujoco_control_sensors_position.urdf.xacro",
                "urdf/"
                "asimov_mujoco_control_sensors.urdf.xacro."
                "before_odom_repair_20260722_141309",
                "urdf/"
                "asimov_mujoco_control_sensors.urdf.xacro."
                "before_odom_repair_20260722_141315",
                "urdf/"
                "asimov_mujoco_control_sensors.urdf.xacro."
                "before_wrist_state_repair_20260723_173154",
            ],
        ),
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
                "launch",
            ),
            glob("launch/*.launch.py"),
        ),
        (
            "share/" + package_name + "/config/layer05_03_position_control",
            ["config/layer05_03_position_control/position_trajectory_controller.yaml"],
        ),
        (
            os.path.join(
                "share",
                package_name,
                "config",
            ),
            (
                glob("config/*.yaml")
                + glob("config/*.yml")
                + glob("config/*.json")
            ),
        ),
    ],

    # Install source-tree validation/runtime utilities into:
    #
    #   install/humanoid_mujoco/lib/humanoid_mujoco/
    #
    # setup.cfg already configures this as the script installation directory,
    # so ros2 run can discover the executable.
    scripts=[
        "tools/simulation_startup_posture_hold.py",
    ],

    install_requires=[
        "setuptools",
    ],

    zip_safe=True,

    maintainer="member1",
    maintainer_email="member1@todo.todo",

    description=(
        "MuJoCo simulation integration for ASIMO v1."
    ),

    license="Apache-2.0",

    tests_require=[
        "pytest",
    ],

    entry_points={
        "console_scripts": [
            (
                "mujoco_joint_impedance_servo_node = "
                "humanoid_mujoco."
                "mujoco_joint_impedance_servo_node:main"
            ),
        ],
    },
)
