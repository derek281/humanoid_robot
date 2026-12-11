cmake_minimum_required(VERSION 3.8)
project(humanoid_moveit_config)

find_package(ament_cmake REQUIRED)

install(DIRECTORY config launch DESTINATION share/${PROJECT_NAME})
install(PROGRAMS scripts/mujoco_joint_state_reference.py
  DESTINATION lib/${PROJECT_NAME} RENAME mujoco_joint_state_reference)

ament_package()
