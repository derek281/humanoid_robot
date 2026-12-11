from setuptools import setup


package_name = 'humanoid_scene_prompt'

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
    description='Build AI scene prompts from ASIMOV semantic perception snapshots.',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'scene_prompt_builder_node = humanoid_scene_prompt.scene_prompt_builder_node:main',
        ],
    },
)
