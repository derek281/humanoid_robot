from setuptools import find_packages, setup
from glob import glob
import os

package_name = 'humanoid_lidar'

setup(
    name=package_name,
    version='0.0.0',

    packages=find_packages(exclude=['test']),

    data_files=[
        (
            'share/ament_index/resource_index/packages',
            ['resource/' + package_name]
        ),

        (
            'share/' + package_name,
            ['package.xml']
        ),

        (
            os.path.join('share', package_name, 'launch'),
            glob('launch/*.launch.py')
        ),

        (
            os.path.join('share', package_name, 'config'),
            glob('config/*.yaml')
        ),
    ],

    install_requires=[
        'setuptools',
    ],

    zip_safe=True,

    maintainer='member1',
    maintainer_email='gazebo@example.com',

    description=(
        'Layer 02-04 SLAMTEC LPX-T1M4 LiDAR integration '
        'for the humanoid robot.'
    ),

    license='Apache-2.0',

    tests_require=[
        'pytest',
    ],

    entry_points={
        'console_scripts': [
            'lidar_supervisor_node = humanoid_lidar.lidar_supervisor_node:main',
            'lidar_virtual_fixture_node = humanoid_lidar.lidar_virtual_fixture_node:main',
            'lidar_acceptance_node = humanoid_lidar.lidar_acceptance_node:main',

        ],
    },
)
