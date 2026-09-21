cmake_minimum_required(VERSION 3.8)

project(humanoid_wbpc_controller)

find_package(ament_cmake REQUIRED)

find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(trajectory_msgs REQUIRED)
find_package(std_msgs REQUIRED)
find_package(Eigen3 REQUIRED)


add_executable(
  wbpc_controller_node
  src/wbpc_controller_node.cpp
  src/wbpc_state_manager.cpp
  src/wbpc_task_manager.cpp
  src/wbpc_posture_task.cpp
  src/wbpc_com_task.cpp
  src/wbpc_foot_pose_task.cpp
  src/wbpc_joint_limit_task.cpp
  src/wbpc_balance_task.cpp
  src/wbpc_null_space.cpp
  src/wbpc_position_reference.cpp
  src/wbpc_jtc_interface.cpp
  src/wbpc_joint_state_adapter.cpp
  src/wbpc_safety_interface.cpp
  src/wbpc_encos_boundary.cpp
  src/wbpc_encos_command_monitor.cpp
  src/wbpc_bumpless_transfer.cpp
  src/wbpc_joint_command_validator.cpp
)

target_include_directories(
  wbpc_controller_node
  PUBLIC
  include
)

ament_target_dependencies(
  wbpc_controller_node
  rclcpp
  sensor_msgs
  geometry_msgs
  trajectory_msgs
  std_msgs
)



add_executable(
  wbpc_ros2_node

  src/wbpc_ros2_node.cpp
  src/wbpc_joint_state_adapter.cpp
  src/wbpc_balance_task.cpp
  src/wbpc_position_reference.cpp
  src/wbpc_jtc_interface.cpp
  src/wbpc_standing_solver.cpp

  src/wbpc_safety_interface.cpp
  src/wbpc_encos_boundary.cpp
  src/wbpc_encos_command_monitor.cpp
  src/wbpc_bumpless_transfer.cpp
  src/wbpc_joint_command_validator.cpp
)


target_include_directories(
  wbpc_ros2_node
  PUBLIC
  include
)


ament_target_dependencies(
  wbpc_ros2_node
  rclcpp
  sensor_msgs
  std_msgs
  trajectory_msgs
)

target_link_libraries(
  wbpc_ros2_node
  Eigen3::Eigen
)


install(
  TARGETS
  wbpc_controller_node
  wbpc_ros2_node
  DESTINATION lib/${PROJECT_NAME}
)


install(
  DIRECTORY
  config
  launch
  DESTINATION share/${PROJECT_NAME}
)


ament_package()


