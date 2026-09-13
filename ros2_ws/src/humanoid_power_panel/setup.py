from setuptools import find_packages
from setuptools import setup

from glob import glob
import os


package_name = 'humanoid_power_panel'


setup(
    name=package_name,
    version='0.1.0',

    packages=find_packages(
        exclude=['test']
    ),

    data_files=[
        (
            'share/ament_index/'
            'resource_index/packages',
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
    maintainer_email='member1@localhost',

    description=(
        'Layer 02-13 NanoPC T6 '
        'power panel GPIO driver'
    ),

    license='Apache-2.0',

    tests_require=[
        'pytest',
    ],

    entry_points={
        'console_scripts': [
            (
                'power_panel_driver = '
                'humanoid_power_panel.'
                'power_panel_driver_node:main'
            ),
        ],
    },
)
