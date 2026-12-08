cmake_minimum_required(VERSION 3.8)
project(encos_driver)

if(NOT CMAKE_CXX_STANDARD)
  set(CMAKE_CXX_STANDARD 17)
endif()
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_lifecycle REQUIRED)
find_package(hardware_interface REQUIRED)
find_package(pluginlib REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(std_msgs REQUIRED)
find_package(diagnostic_msgs REQUIRED)
find_package(humanoid_control_msgs REQUIRED)
find_package(encos_interfaces REQUIRED)
find_package(Threads REQUIRED)

# Existing low-level ENCOS transport/protocol/core.
add_library(encos_core
  src/protocol.cpp
  src/socketcan.cpp
  src/driver_core.cpp
)

target_include_directories(encos_core PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)

target_compile_options(encos_core PRIVATE
  -Wall
  -Wextra
  -Wpedantic
)

target_link_libraries(encos_core PUBLIC
  Threads::Threads
)

# Stage 2A links this static core into the shared ros2_control plugin.
set_target_properties(encos_core PROPERTIES
  POSITION_INDEPENDENT_CODE ON
)

# Existing standalone lifecycle ROS node.
# Keep this for bench/maintenance only. Do not run it at the same time as the
# ros2_control SystemInterface once either path can own real hardware.
add_library(encos_ros
  src/encos_driver_node.cpp
)

target_include_directories(encos_ros PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)

target_compile_options(encos_ros PRIVATE
  -Wall
  -Wextra
  -Wpedantic
)

target_link_libraries(encos_ros
  encos_core
)

ament_target_dependencies(encos_ros
  rclcpp
  rclcpp_lifecycle
  sensor_msgs
  std_msgs
  diagnostic_msgs
  humanoid_control_msgs
  encos_interfaces
)

add_executable(encos_driver_node
  src/main.cpp
)

target_link_libraries(encos_driver_node
  encos_ros
)

ament_target_dependencies(encos_driver_node
  rclcpp
  rclcpp_lifecycle
)

# ros2_control SystemInterface.
# Stage 2A uses DriverCore for FEEDBACK ONLY on vcan interfaces.
# write() is hard-blocked and on_init() refuses physical canX interfaces.
add_library(encos_system_interface SHARED
  src/encos_system_interface.cpp
  src/virtual_encos_system_interface.cpp
)

target_include_directories(encos_system_interface PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)

target_compile_options(encos_system_interface PRIVATE
  -Wall
  -Wextra
  -Wpedantic
)

target_link_libraries(encos_system_interface
  encos_core
)

ament_target_dependencies(
  encos_system_interface
  rclcpp
  rclcpp_lifecycle
  hardware_interface
  pluginlib
  std_msgs
)

pluginlib_export_plugin_description_file(
  hardware_interface
  encos_system_interface_plugin.xml
)

install(
  TARGETS
    encos_core
    encos_ros
    encos_system_interface
    encos_driver_node
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION lib/${PROJECT_NAME}
)

install(
  DIRECTORY include/
  DESTINATION include
)




install(
  FILES
 encos_system_interface_plugin.xml
  DESTINATION share/${PROJECT_NAME}
)




if(BUILD_TESTING)
  find_package(ament_cmake_gtest REQUIRED)

  ament_add_gtest(test_protocol
    test/test_protocol.cpp
  )

  if(TARGET test_protocol)
    target_link_libraries(test_protocol
      encos_core
    )
    target_include_directories(test_protocol PRIVATE
      include
    )
  endif()
endif()

ament_export_include_directories(include)
ament_export_libraries(
  encos_core
  encos_ros
  encos_system_interface
)
ament_export_dependencies(
  hardware_interface
  pluginlib
)







# ============================================================
# ENCOS PRODUCTION RUNTIME ALLOWLIST
# ============================================================
#
# Do NOT replace these FILES/PROGRAMS entries with
# install(DIRECTORY config launch ...).
#
# NanoPC runtime delivery intentionally excludes development,
# bench, Stage2, legacy VCAN and validation artifacts.
# ============================================================

install(
  FILES
    launch/encos_driver.launch.py
    launch/encos_nanopc_full23.launch.py
  
    launch/encos_nanopc_full23_can.launch.py
    launch/encos_nanopc_full23_vcan.launch.py
  DESTINATION share/${PROJECT_NAME}/launch
)

install(
  FILES
    config/encos_runtime.yaml
    config/encos_nanopc_full23.urdf
    config/encos_nanopc_full23_controllers.yaml
    config/encos_nanopc_full23_jtc.yaml
    config/robot1_2usbcan.yaml
  DESTINATION
    share/${PROJECT_NAME}/config
)

install(
  PROGRAMS
    scripts/encos_vcan_23_safe_pose_sim.py
  DESTINATION
    share/${PROJECT_NAME}/scripts
)

# END ENCOS PRODUCTION RUNTIME ALLOWLIST

ament_package()

# NanoPC T6 actual-mode / virtual ENCOS runtime files.


