cmake_minimum_required(VERSION 3.8)
project(humanoid_speaker)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)
find_package(std_srvs REQUIRED)
find_package(diagnostic_msgs REQUIRED)
find_package(humanoid_audio_msgs REQUIRED)
find_package(ALSA REQUIRED)

#
# ============================================================
# PCM processor library
# ============================================================
#

add_library(
  speaker_pcm_processor
  STATIC
  src/pcm_processor.cpp
)

target_compile_features(
  speaker_pcm_processor
  PUBLIC
  cxx_std_17
)

target_include_directories(
  speaker_pcm_processor
  PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)

#
# ============================================================
# Layer 02-07.06 VirtualSpeakerBackend library
# ============================================================
#

add_library(
  speaker_virtual_backend
  STATIC
  src/virtual_speaker_backend.cpp
)

target_compile_features(
  speaker_virtual_backend
  PUBLIC
  cxx_std_17
)

target_include_directories(
  speaker_virtual_backend
  PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)

#
# ============================================================
# Main /speaker_output executable
# ============================================================
#


#
# ============================================================
# Layer 02-07.10 ALSA backend library
# ============================================================
#

add_library(
  speaker_alsa_backend
  STATIC
  src/alsa_speaker_backend.cpp
)

target_compile_features(
  speaker_alsa_backend
  PUBLIC
  cxx_std_17
)

target_include_directories(
  speaker_alsa_backend
  PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:include>
    ${ALSA_INCLUDE_DIRS}
)

target_link_libraries(
  speaker_alsa_backend
  ${ALSA_LIBRARIES}
)

add_executable(
  speaker_output
  src/speaker_output.cpp
)

target_compile_features(
  speaker_output
  PUBLIC
  cxx_std_17
)

target_include_directories(
  speaker_output
  PRIVATE
  include
)

target_link_libraries(
  speaker_output
  speaker_pcm_processor
  speaker_virtual_backend

  speaker_alsa_backend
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
# ============================================================
# Layer 02-07.04 PCM processing test
# ============================================================
#

add_executable(
  speaker_pcm_processing_test
  src/speaker_pcm_processing_test.cpp
)

target_compile_features(
  speaker_pcm_processing_test
  PUBLIC
  cxx_std_17
)

target_include_directories(
  speaker_pcm_processing_test
  PRIVATE
  include
)

target_link_libraries(
  speaker_pcm_processing_test
  speaker_pcm_processor
)

#
# ============================================================
# Layer 02-07.05 backend contract test
# ============================================================
#

add_executable(
  speaker_backend_contract_test
  src/speaker_backend_contract_test.cpp
)

target_compile_features(
  speaker_backend_contract_test
  PUBLIC
  cxx_std_17
)

target_include_directories(
  speaker_backend_contract_test
  PRIVATE
  include
)

#
# ============================================================
# Layer 02-07.06 virtual backend test
# ============================================================
#

add_executable(
  speaker_virtual_backend_test
  src/speaker_virtual_backend_test.cpp
)

target_compile_features(
  speaker_virtual_backend_test
  PUBLIC
  cxx_std_17
)

target_include_directories(
  speaker_virtual_backend_test
  PRIVATE
  include
)

target_link_libraries(
  speaker_virtual_backend_test
  speaker_virtual_backend
)

#
# ============================================================
# Install executables
# ============================================================
#


#
# ============================================================
# Layer 02-07.07 speaker supervisor
# ============================================================
#

add_executable(
  speaker_supervisor
  src/speaker_supervisor.cpp
)

target_compile_features(
  speaker_supervisor
  PUBLIC
  cxx_std_17
)

target_include_directories(
  speaker_supervisor
  PRIVATE
  include
)

ament_target_dependencies(
  speaker_supervisor
  rclcpp
  diagnostic_msgs
  humanoid_audio_msgs
)




#
# ============================================================
# Layer 02-07.08 virtual speaker fixture
# ============================================================
#

add_executable(
  speaker_virtual_fixture
  src/speaker_virtual_fixture.cpp
)

target_compile_features(
  speaker_virtual_fixture
  PUBLIC
  cxx_std_17
)

ament_target_dependencies(
  speaker_virtual_fixture
  rclcpp
  humanoid_audio_msgs
)


#
# ============================================================
# Layer 02-07.08 automated acceptance
# ============================================================
#

add_executable(
  speaker_acceptance
  src/speaker_acceptance.cpp
)

target_compile_features(
  speaker_acceptance
  PUBLIC
  cxx_std_17
)

ament_target_dependencies(
  speaker_acceptance
  rclcpp
  diagnostic_msgs
)


#
# ============================================================
# Layer 02-07.09 fault injection and recovery test
# ============================================================
#

add_executable(
  speaker_fault_injection_test
  src/speaker_fault_injection_test.cpp
)

target_compile_features(
  speaker_fault_injection_test
  PUBLIC
  cxx_std_17
)

ament_target_dependencies(
  speaker_fault_injection_test
  rclcpp
  diagnostic_msgs
  humanoid_audio_msgs
)


#
# ============================================================
# Layer 02-07.10 ALSA backend contract test
# ============================================================
#

add_executable(
  speaker_alsa_backend_contract_test
  src/speaker_alsa_backend_contract_test.cpp
)

target_compile_features(
  speaker_alsa_backend_contract_test
  PUBLIC
  cxx_std_17
)

target_include_directories(
  speaker_alsa_backend_contract_test
  PRIVATE
  include
)

target_link_libraries(
  speaker_alsa_backend_contract_test
  speaker_alsa_backend
)

install(
  TARGETS
    speaker_output
    speaker_supervisor
    speaker_pcm_processing_test
    speaker_backend_contract_test
    speaker_virtual_backend_test
    speaker_virtual_fixture
    speaker_acceptance
    speaker_fault_injection_test
      speaker_alsa_backend_contract_test
  DESTINATION lib/${PROJECT_NAME}
)

#
# ============================================================
# Install libraries
# ============================================================
#

install(
  TARGETS
    speaker_pcm_processor
    speaker_virtual_backend
      speaker_alsa_backend
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin
)

#
# ============================================================
# Install public headers
# ============================================================
#

install(
  DIRECTORY include/
  DESTINATION include
)

#
# ============================================================
# Install launch/config
# ============================================================
#

install(
  DIRECTORY
    config
    launch
  DESTINATION share/${PROJECT_NAME}
)

ament_export_include_directories(include)


install(
  DIRECTORY docs
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
