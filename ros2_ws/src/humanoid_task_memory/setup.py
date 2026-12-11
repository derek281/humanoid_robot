from setuptools import setup


package_name = 'humanoid_task_memory'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    tests_require=['pytest'],
    zip_safe=True,
    maintainer='member1',
    maintainer_email='gazebo@example.com',
    description='Remember ASIMOV skill task context and observed lifecycle state.',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'task_memory_node = humanoid_task_memory.task_memory_node:main',
        ],
    },
)
