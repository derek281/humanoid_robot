cmake_minimum_required(VERSION 3.8)

project(humanoid_microphone)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()


find_package(ament_cmake REQUIRED)

find_package(rclcpp REQUIRED)

find_package(std_msgs REQUIRED)
find_package(std_srvs REQUIRED)

find_package(diagnostic_msgs REQUIRED)
find_package(diagnostic_updater REQUIRED)

find_package(humanoid_audio_msgs REQUIRED)

find_package(ALSA REQUIRED)
find_package(Threads REQUIRED)

find_package(PkgConfig REQUIRED)

pkg_check_modules(
  LIBUSB
  REQUIRED
  libusb-1.0
)


# =========================================================
# Virtual fixture
# =========================================================

add_executable(
  microphone_array_virtual_fixture
  src/microphone_array_virtual_fixture.cpp
)

ament_target_dependencies(
  microphone_array_virtual_fixture
  rclcpp
  std_msgs
  diagnostic_msgs
  humanoid_audio_msgs
)


# =========================================================
# Physical ALSA broadcaster
# =========================================================

add_executable(
  microphone_array_broadcaster
  src/microphone_array_broadcaster.cpp
)

ament_target_dependencies(
  microphone_array_broadcaster
  rclcpp
  humanoid_audio_msgs
)

target_include_directories(
  microphone_array_broadcaster
  PRIVATE
    ${ALSA_INCLUDE_DIRS}
    ${LIBUSB_INCLUDE_DIRS}
)

target_link_directories(
  microphone_array_broadcaster
  PRIVATE
    ${LIBUSB_LIBRARY_DIRS}
)

target_link_libraries(
  microphone_array_broadcaster
  ${ALSA_LIBRARIES}
  ${LIBUSB_LIBRARIES}
  Threads::Threads
)


# =========================================================
# XVF3800 USB control probe
# =========================================================

add_executable(
  microphone_array_usb_control_probe
  src/microphone_array_usb_control_probe.cpp
)

ament_target_dependencies(
  microphone_array_usb_control_probe
  rclcpp
  std_msgs
  humanoid_audio_msgs
)

target_include_directories(
  microphone_array_usb_control_probe
  PRIVATE
    ${LIBUSB_INCLUDE_DIRS}
)

target_link_directories(
  microphone_array_usb_control_probe
  PRIVATE
    ${LIBUSB_LIBRARY_DIRS}
)

target_link_libraries(
  microphone_array_usb_control_probe
  ${LIBUSB_LIBRARIES}
)


# =========================================================
# Supervisor
# =========================================================

add_executable(
  microphone_array_supervisor
  src/microphone_array_supervisor.cpp
)

ament_target_dependencies(
  microphone_array_supervisor
  rclcpp
  std_msgs
  diagnostic_msgs
  humanoid_audio_msgs
)


# =========================================================
# Acceptance
# =========================================================

add_executable(
  microphone_array_acceptance
  src/microphone_array_acceptance.cpp
)

ament_target_dependencies(
  microphone_array_acceptance
  rclcpp
  diagnostic_msgs
)




# =========================================================
# WinDevPC WSLg / PulseAudio PC microphone
# =========================================================

add_executable(
  pc_microphone_node
  src/pc_microphone_node.cpp
)

ament_target_dependencies(
  pc_microphone_node
  rclcpp
  humanoid_audio_msgs
)

target_link_libraries(
  pc_microphone_node
  Threads::Threads
)


# =========================================================
# Audio source selector (XVF3800 | PC -> /stt/audio/input)
# =========================================================

add_executable(
  audio_source_selector
  src/audio_source_selector.cpp
)

ament_target_dependencies(
  audio_source_selector
  rclcpp
  humanoid_audio_msgs
)

# =========================================================
# Install
# =========================================================

install(
  TARGETS
    microphone_array_virtual_fixture
    microphone_array_broadcaster
    microphone_array_usb_control_probe
    microphone_array_supervisor
    microphone_array_acceptance
    pc_microphone_node
    audio_source_selector
  DESTINATION
    lib/${PROJECT_NAME}
)


install(
  DIRECTORY
    config
    launch
  DESTINATION
    share/${PROJECT_NAME}
)


ament_package()
