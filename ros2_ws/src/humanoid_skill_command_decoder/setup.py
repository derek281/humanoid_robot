from setuptools import setup


package_name = 'humanoid_skill_command_decoder'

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
    description='Decode AI and voice inputs into high-level ASIMOV skill candidates.',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'skill_command_decoder_node = '
            'humanoid_skill_command_decoder.skill_command_decoder_node:main',
        ],
    },
)
