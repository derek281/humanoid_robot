cmake_minimum_required(VERSION 3.8)
project(humanoid_speaker)

if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  add_compile_options(
    -Wall
    -Wextra
    -Wpedantic
  )
endif()


find_package(ament_cmake REQUIRED)

find_package(rclcpp REQUIRED)

find_package(std_msgs REQUIRED)
find_package(std_srvs REQUIRED)

find_package(diagnostic_msgs REQUIRED)

find_package(humanoid_audio_msgs REQUIRED)


#
# Common PCM processor
#

add_library(
  speaker_pcm_processor
  STATIC

  src/pcm_processor.cpp
)


target_include_directories(
  speaker_pcm_processor
  PUBLIC

  $<BUILD_INTERFACE:
    ${CMAKE_CURRENT_SOURCE_DIR}/include>

  $<INSTALL_INTERFACE:include>
)


target_compile_features(
  speaker_pcm_processor
  PUBLIC
  cxx_std_17
)


#
# Production speaker output node
#

add_executable(
  speaker_output

  src/speaker_output.cpp
)


target_include_directories(
  speaker_output
  PRIVATE

  ${CMAKE_CURRENT_SOURCE_DIR}/include
)


target_compile_features(
  speaker_output
  PUBLIC
  cxx_std_17
)


target_link_libraries(
  speaker_output

  speaker_pcm_processor
)


ament_target_dependencies(
  speaker_output

  rclcpp
  std_msgs
  std_srvs
  diagnostic_msgs

  humanoid_audio_msgs
)


#
# Deterministic PCM processing self-test
#

add_executable(
  speaker_pcm_processing_test

  src/speaker_pcm_processing_test.cpp
)


target_include_directories(
  speaker_pcm_processing_test
  PRIVATE

  ${CMAKE_CURRENT_SOURCE_DIR}/include
)


target_compile_features(
  speaker_pcm_processing_test
  PUBLIC
  cxx_std_17
)


target_link_libraries(
  speaker_pcm_processing_test

  speaker_pcm_processor
)


#
# Installation
#

install(
  TARGETS
    speaker_output
    speaker_pcm_processing_test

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
