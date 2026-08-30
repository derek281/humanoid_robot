from glob import glob
from setuptools import find_packages, setup

package_name = 'humanoid_bms'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', glob('launch/*.launch.py')),
        ('share/' + package_name + '/config', glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='member1',
    maintainer_email='member1@example.com',
    description='Layer 02-11 BMS driver with virtual and I2C/SMBus backends.',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'bms_driver = humanoid_bms.bms_driver_node:main',
            'bms_supervisor = humanoid_bms.bms_supervisor_node:main',
            'bms_acceptance = humanoid_bms.bms_acceptance_node:main',
            'bms_fault_fixture = humanoid_bms.bms_fault_fixture_node:main',
        ],
    },
)
