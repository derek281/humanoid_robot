cmake_minimum_required(VERSION 3.8)
project(humanoid_speaker)

if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)
find_package(std_srvs REQUIRED)
find_package(diagnostic_msgs REQUIRED)
find_package(humanoid_audio_msgs REQUIRED)

add_executable(speaker_output src/speaker_output.cpp)
target_compile_features(speaker_output PUBLIC cxx_std_17)
ament_target_dependencies(
  speaker_output
  rclcpp
  std_msgs
  std_srvs
  diagnostic_msgs
  humanoid_audio_msgs
)

install(TARGETS speaker_output DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY config launch DESTINATION share/${PROJECT_NAME})

ament_package()
