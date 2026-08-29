cmake_minimum_required(VERSION 3.8)

project(humanoid_imu)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(
    -Wall
    -Wextra
    -Wpedantic
  )
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(tf2 REQUIRED)
find_package(diagnostic_msgs REQUIRED)
find_package(std_srvs REQUIRED)

add_executable(
  pelvis_imu_broadcaster
  src/pelvis_imu_broadcaster.cpp
)

ament_target_dependencies(
  pelvis_imu_broadcaster
  rclcpp
  sensor_msgs
  tf2
)

add_executable(
  pelvis_imu_acceptance
  src/pelvis_imu_acceptance.cpp
)

ament_target_dependencies(
  pelvis_imu_acceptance
  rclcpp
  sensor_msgs
)

add_executable(
  pelvis_imu_supervisor
  src/pelvis_imu_supervisor.cpp
)

ament_target_dependencies(
  pelvis_imu_supervisor
  rclcpp
  sensor_msgs
  diagnostic_msgs
  std_srvs
)

add_executable(
  pelvis_imu_virtual_fixture
  src/pelvis_imu_virtual_fixture.cpp
)

ament_target_dependencies(
  pelvis_imu_virtual_fixture
  rclcpp
  sensor_msgs
)

install(
  TARGETS
    pelvis_imu_broadcaster
    pelvis_imu_acceptance
    pelvis_imu_supervisor
    pelvis_imu_virtual_fixture

  DESTINATION
    lib/${PROJECT_NAME}
)

install(
  DIRECTORY
    launch
    config

  DESTINATION
    share/${PROJECT_NAME}
)

ament_package()
