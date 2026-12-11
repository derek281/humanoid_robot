from setuptools import setup


package_name = 'humanoid_human_confirmation'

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
    description='Review ASIMOV skill candidates before releasing commands to Layer 07.',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'human_confirmation_node = humanoid_human_confirmation.human_confirmation_node:main',
        ],
    },
)
