cmake_minimum_required(VERSION 3.8)
project(encos_driver)

if(NOT CMAKE_CXX_STANDARD)
  set(CMAKE_CXX_STANDARD 17)
endif()
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_lifecycle REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(std_msgs REQUIRED)
find_package(diagnostic_msgs REQUIRED)
find_package(humanoid_control_msgs REQUIRED)
find_package(encos_interfaces REQUIRED)
find_package(Threads REQUIRED)

add_library(encos_core
  src/protocol.cpp
  src/socketcan.cpp
  src/driver_core.cpp
)
target_include_directories(encos_core PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)
target_compile_options(encos_core PRIVATE -Wall -Wextra -Wpedantic)
target_link_libraries(encos_core PUBLIC Threads::Threads)

add_library(encos_ros
  src/encos_driver_node.cpp
)
target_include_directories(encos_ros PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)
target_compile_options(encos_ros PRIVATE -Wall -Wextra -Wpedantic)
target_link_libraries(encos_ros encos_core)
ament_target_dependencies(encos_ros
  rclcpp rclcpp_lifecycle sensor_msgs std_msgs diagnostic_msgs humanoid_control_msgs encos_interfaces
)

add_executable(encos_driver_node src/main.cpp)

target_link_libraries(encos_driver_node encos_ros)

ament_target_dependencies(encos_driver_node rclcpp rclcpp_lifecycle)

install(TARGETS encos_core encos_ros encos_driver_node
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION lib/${PROJECT_NAME}
)
install(DIRECTORY include/ DESTINATION include)
install(DIRECTORY config launch DESTINATION share/${PROJECT_NAME})
install(PROGRAMS tools/encos_vcan_sim.py tools/setup_socketcan_usb.sh tools/check_robot1_impedance_interface.sh DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(test_protocol test/test_protocol.cpp)
  if(TARGET test_protocol)
    target_link_libraries(test_protocol encos_core)
    target_include_directories(test_protocol PRIVATE include)
  endif()
endif()

ament_export_include_directories(include)
ament_export_libraries(encos_core)
ament_package()
