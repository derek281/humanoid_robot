cmake_minimum_required(VERSION 3.8)

project(humanoid_balance_controller)


find_package(ament_cmake REQUIRED)

find_package(rclcpp REQUIRED)

find_package(std_msgs REQUIRED)

find_package(sensor_msgs REQUIRED)

find_package(geometry_msgs REQUIRED)

find_package(trajectory_msgs REQUIRED)

find_package(humanoid_control_msgs REQUIRED)

find_package(diagnostic_msgs REQUIRED)

find_package(tf2_ros REQUIRED)

find_package(Eigen3 REQUIRED)



include_directories(
  include
)



add_executable(
  balance_controller_node

  src/balance_controller_node.cpp

  src/robot_state_interface.cpp

  src/lipm_model.cpp

  src/dcm_model.cpp

  src/dcm_error_model.cpp

  src/balance_feedback_controller.cpp

  src/balance_reference_generator.cpp

  src/jtc_balance_adapter.cpp

  src/jtc_balance_adapter.cpp
)



ament_target_dependencies(
  balance_controller_node

  rclcpp

  std_msgs

  sensor_msgs

  geometry_msgs

  trajectory_msgs

  trajectory_msgs

  humanoid_control_msgs

  diagnostic_msgs

  tf2_ros
)



target_link_libraries(
  balance_controller_node

  Eigen3::Eigen
)



install(
  TARGETS

  balance_controller_node

  DESTINATION
  lib/${PROJECT_NAME}
)



install(
  DIRECTORY

  include/

  DESTINATION
  include
)





add_executable(
  com_estimator_node

  src/com_estimator_node.cpp
)


ament_target_dependencies(
  com_estimator_node

  rclcpp

  std_msgs

  geometry_msgs

  trajectory_msgs

  trajectory_msgs

  humanoid_control_msgs
)


install(
  TARGETS

  com_estimator_node

  DESTINATION
  lib/${PROJECT_NAME}
)




add_executable(
  support_estimator_node

  src/support_estimator_node.cpp
)


ament_target_dependencies(
  support_estimator_node

  rclcpp

  std_msgs

  humanoid_control_msgs
)


install(
  TARGETS

  support_estimator_node

  DESTINATION
  lib/${PROJECT_NAME}
)




add_executable(
  balance_diagnostic_node

  src/balance_diagnostic_node.cpp
)


ament_target_dependencies(
  balance_diagnostic_node

  rclcpp

  std_msgs
)


install(
  TARGETS

  balance_diagnostic_node

  DESTINATION
  lib/${PROJECT_NAME}
)


ament_package()
