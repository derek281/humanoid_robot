cmake_minimum_required(VERSION 3.8)

project(encos_calibration_runtime)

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
find_package(yaml-cpp REQUIRED)
find_package(OpenSSL REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(std_msgs REQUIRED)

find_package(encos_driver REQUIRED)
find_package(encos_calibration_msgs REQUIRED)
find_package(encos_calibration_control REQUIRED)

add_library(calibration_runtime_node_lib
  src/calibration_runtime_node.cpp
  src/calibration_database.cpp
)

target_link_libraries(calibration_runtime_node_lib yaml-cpp OpenSSL::Crypto)

target_include_directories(calibration_runtime_node_lib PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)

ament_target_dependencies(calibration_runtime_node_lib
  rclcpp
  sensor_msgs
  std_msgs
  encos_driver
  encos_calibration_msgs
  encos_calibration_control
)

add_executable(encos_calibration_runtime_node
  src/calibration_runtime_main.cpp
)

target_link_libraries(encos_calibration_runtime_node
  calibration_runtime_node_lib
)

ament_target_dependencies(encos_calibration_runtime_node
  rclcpp
)

add_executable(calibration_runtime_self_test
  src/calibration_runtime_self_test.cpp
)

add_executable(virtual_joint_workflow_runtime_self_test
  src/virtual_joint_workflow_runtime_self_test.cpp
)

add_executable(full_23_joint_virtual_calibration_runtime_self_test
  src/full_23_joint_virtual_calibration_runtime_self_test.cpp
)

add_executable(calibration_motor_can_fault_runtime_self_test
  src/calibration_motor_can_fault_runtime_self_test.cpp
)

target_link_libraries(calibration_motor_can_fault_runtime_self_test
  calibration_runtime_node_lib
)

ament_target_dependencies(calibration_motor_can_fault_runtime_self_test
  rclcpp
  encos_calibration_msgs
  encos_driver
)

target_link_libraries(full_23_joint_virtual_calibration_runtime_self_test
  calibration_runtime_node_lib
)

ament_target_dependencies(full_23_joint_virtual_calibration_runtime_self_test
  rclcpp
  encos_calibration_msgs
  encos_driver
)

target_link_libraries(virtual_joint_workflow_runtime_self_test
  calibration_runtime_node_lib
)

ament_target_dependencies(virtual_joint_workflow_runtime_self_test
  rclcpp
  encos_calibration_msgs
)

target_link_libraries(calibration_runtime_self_test
  calibration_runtime_node_lib
)

ament_target_dependencies(calibration_runtime_self_test
  rclcpp
  sensor_msgs
  std_msgs
  encos_calibration_msgs
)

install(
  TARGETS
    calibration_runtime_node_lib
    encos_calibration_runtime_node
    calibration_runtime_self_test
    virtual_joint_workflow_runtime_self_test
    full_23_joint_virtual_calibration_runtime_self_test
    calibration_motor_can_fault_runtime_self_test

  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION lib/${PROJECT_NAME}
)

install(
  DIRECTORY include/
  DESTINATION include
)

ament_export_include_directories(include)

ament_export_dependencies(
  rclcpp
  sensor_msgs
  std_msgs
  encos_driver
  encos_calibration_msgs
  encos_calibration_control
)

if(BUILD_TESTING)
  find_package(ament_cmake_test REQUIRED)
  find_package(Python3 REQUIRED COMPONENTS Interpreter)
  ament_add_test(persistent_database
    COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/test/test_persistent_database.py
      $<TARGET_FILE:encos_calibration_runtime_node>
    TIMEOUT 150
    GENERATE_RESULT_FOR_RETURN_CODE_ZERO
  )
endif()

ament_package()
