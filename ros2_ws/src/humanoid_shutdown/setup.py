from glob import glob
import os

from setuptools import find_packages
from setuptools import setup


package_name = 'humanoid_shutdown'


setup(
    name=package_name,
    version='0.1.0',

    packages=find_packages(
        exclude=['test'],
    ),

    data_files=[
        (
            'share/ament_index/resource_index/packages',
            [
                'resource/' + package_name,
            ],
        ),

        (
            'share/' + package_name,
            [
                'package.xml',
            ],
        ),

        (
            os.path.join(
                'share',
                package_name,
                'config',
            ),
            glob('config/*.yaml'),
        ),

        (
            os.path.join(
                'share',
                package_name,
                'launch',
            ),
            glob('launch/*.launch.py'),
        ),
    ],

    install_requires=[
        'setuptools',
    ],

    zip_safe=True,

    maintainer='member1',
    maintainer_email='gazebo@example.com',

    description=(
        'Humanoid Layer 02-13 '
        'graceful shutdown system'
    ),

    license='Apache-2.0',

    entry_points={
        'console_scripts': [
            (
                'shutdown_coordinator = '
                'humanoid_shutdown.'
                'shutdown_coordinator_node:main'
            ),
            (
                'shutdown_motion_inhibit = '
                'humanoid_shutdown.'
                'shutdown_motion_inhibit_node:main'
            ),
            (
                'virtual_shutdown_agent = '
                'humanoid_shutdown.'
                'virtual_shutdown_agent_node:main'
            ),
            (
                'shutdown_agent = '
                'humanoid_shutdown.'
                'shutdown_agent_node:main'
            ),
        ],
    },
)
