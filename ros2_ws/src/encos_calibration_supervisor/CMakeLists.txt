cmake_minimum_required(VERSION 3.8)

project(encos_calibration_supervisor)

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
find_package(std_msgs REQUIRED)
find_package(encos_driver REQUIRED)
find_package(encos_calibration_msgs REQUIRED)

add_library(calibration_supervisor_node_lib
  src/calibration_supervisor_node.cpp
)

target_include_directories(calibration_supervisor_node_lib PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)

ament_target_dependencies(calibration_supervisor_node_lib
  rclcpp
  std_msgs
  encos_driver
  encos_calibration_msgs
)

add_executable(encos_calibration_supervisor_node
  src/calibration_supervisor_main.cpp
)

target_link_libraries(encos_calibration_supervisor_node
  calibration_supervisor_node_lib
)

ament_target_dependencies(encos_calibration_supervisor_node
  rclcpp
)

add_executable(calibration_supervisor_self_test
  src/calibration_supervisor_self_test.cpp
)

target_link_libraries(calibration_supervisor_self_test
  calibration_supervisor_node_lib
)

ament_target_dependencies(calibration_supervisor_self_test
  rclcpp
  std_msgs
  encos_calibration_msgs
  encos_driver
)

install(
  TARGETS
    calibration_supervisor_node_lib
    encos_calibration_supervisor_node
    calibration_supervisor_self_test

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
  std_msgs
  encos_driver
  encos_calibration_msgs
)

ament_package()
