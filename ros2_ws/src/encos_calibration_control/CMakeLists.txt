cmake_minimum_required(VERSION 3.8)

project(encos_calibration_control)

if(NOT CMAKE_CXX_STANDARD)
  set(CMAKE_CXX_STANDARD 17)
endif()

set(CMAKE_CXX_STANDARD_REQUIRED ON)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(
    -Wall
    -Wextra
    -Wpedantic
  )
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_action REQUIRED)
find_package(control_msgs REQUIRED)
find_package(trajectory_msgs REQUIRED)
find_package(builtin_interfaces REQUIRED)
find_package(encos_driver REQUIRED)

add_library(calibration_jtc_action_client
  src/calibration_jtc_action_client.cpp
)

target_include_directories(calibration_jtc_action_client PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)

ament_target_dependencies(calibration_jtc_action_client
  rclcpp
  rclcpp_action
  control_msgs
  trajectory_msgs
  builtin_interfaces
  encos_driver
)

add_executable(calibration_jtc_integration_self_test
  src/calibration_jtc_integration_self_test.cpp
)

target_link_libraries(calibration_jtc_integration_self_test
  calibration_jtc_action_client
)

ament_target_dependencies(calibration_jtc_integration_self_test
  rclcpp
  rclcpp_action
  control_msgs
  trajectory_msgs
  builtin_interfaces
  encos_driver
)

install(
  TARGETS
    calibration_jtc_action_client
    calibration_jtc_integration_self_test

  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION lib/${PROJECT_NAME}
)

install(
  DIRECTORY include/
  DESTINATION include
)

ament_export_include_directories(include)

ament_export_libraries(calibration_jtc_action_client)

ament_export_dependencies(
  rclcpp
  rclcpp_action
  control_msgs
  trajectory_msgs
  builtin_interfaces
  encos_driver
)

ament_package()
