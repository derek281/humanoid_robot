from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'humanoid_slam'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        (
            'share/ament_index/resource_index/packages',
            ['resource/' + package_name],
        ),
        (
            os.path.join('share', package_name),
            ['package.xml'],
        ),
        (
            os.path.join('share', package_name, 'launch'),
            glob('launch/*.launch.py'),
        ),
        (
            os.path.join('share', package_name, 'config'),
            glob('config/*.yaml'),
        ),
        (
            os.path.join('share', package_name, 'maps'),
            glob('maps/*'),
        ),
        (
            os.path.join('share', package_name, 'rviz'),
            glob('rviz/*.rviz'),
        ),
    ],
    install_requires=[
        'setuptools',
    ],
    zip_safe=True,
    maintainer='Robot Development Team',
    maintainer_email='robot-development-team@example.com',
    description=(
        'Humanoid robot SLAM integration package for 2D LiDAR mapping, '
        'RGB-D mapping, localization, monitoring, visualization, and '
        'simulation-to-real interface validation.'
    ),
    license='Apache-2.0',
    tests_require=[
        'pytest',
    ],
    entry_points={
        'console_scripts': [
                "slam_status_node = humanoid_slam.slam_status_node:main",
                "map_image_node = humanoid_slam.map_image_node:main",
                "interface_monitor_node = humanoid_slam.interface_monitor_node:main",
        ],
    },
)
