import os
from glob import glob

from setuptools import find_packages, setup


package_name = 'humanoid_power_monitor'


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
            'share/' + package_name,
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
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Humanoid Robot Development Team',
    maintainer_email='robot@example.com',
    description='Canonical battery and power health monitor.',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            (
                'power_monitor_node = '
                'humanoid_power_monitor.power_monitor_node:main'
            ),
        ],
    },
)
