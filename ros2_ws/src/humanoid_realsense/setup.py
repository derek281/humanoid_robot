from glob import glob
from setuptools import find_packages, setup

package_name = 'humanoid_realsense'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', glob('launch/*.launch.py')),
        ('share/' + package_name + '/config', glob('config/*.yaml')),
        ('share/' + package_name + '/scripts', glob('scripts/*')),
        ('share/' + package_name + '/docs', glob('docs/*.md')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Humanoid Robot Development Team',
    maintainer_email='robotics@example.com',
    description='Layer 02-03 Intel RealSense RGB-D integration and health supervision.',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'realsense_supervisor_node = humanoid_realsense.realsense_supervisor_node:main',
            'realsense_acceptance_node = humanoid_realsense.realsense_acceptance_node:main',
        ],
    },
)
