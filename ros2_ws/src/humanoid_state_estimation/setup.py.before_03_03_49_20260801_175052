from glob import glob
from setuptools import find_packages, setup

package_name = 'humanoid_state_estimation'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/config', glob('config/*.yaml')),
        ('share/' + package_name + '/launch', glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='member1',
    maintainer_email='gazebo@example.com',
    description='TODO: Package description',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'humanoid_floating_base_estimator = humanoid_state_estimation.floating_base_estimator_node:main',
            'humanoid_odometry_publisher = humanoid_state_estimation.odometry_publisher_node:main',
            'humanoid_odom_tf_publisher = humanoid_state_estimation.odom_tf_publisher_node:main',
            'humanoid_pelvis_tf_publisher = humanoid_state_estimation.pelvis_tf_publisher_node:main',
                    "humanoid_pipeline_watchdog = humanoid_state_estimation.pipeline_watchdog_node:main",
                    'humanoid_state_input_router = humanoid_state_estimation.input_router_node:main',
],
    },
)
