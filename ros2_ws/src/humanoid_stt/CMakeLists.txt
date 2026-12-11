cmake_minimum_required(VERSION 3.8)

project(humanoid_stt)

if(NOT CMAKE_CXX_STANDARD)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
endif()

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()


find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)
find_package(humanoid_audio_msgs REQUIRED)
find_package(Threads REQUIRED)


# =========================================================
# whisper.cpp (local CPU build, linked in-process)
# =========================================================

get_filename_component(
  STT_OFFLINE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../../../offline_pkg/stt" ABSOLUTE
)

set(
  WHISPER_ROOT
  "${STT_OFFLINE_DIR}/whisper.cpp-1.9.4"
  CACHE PATH
  "whisper.cpp source tree (with include/ and build/)"
)

set(
  WHISPER_LIB_DIR
  "${WHISPER_ROOT}/build/bin"
  CACHE PATH
  "Directory holding libwhisper.so and the libggml*.so libraries"
)

find_path(
  WHISPER_INCLUDE_DIR
  whisper.h
  PATHS "${WHISPER_ROOT}/include"
  NO_DEFAULT_PATH
)

find_path(
  GGML_INCLUDE_DIR
  ggml.h
  PATHS "${WHISPER_ROOT}/ggml/include"
  NO_DEFAULT_PATH
)

foreach(LIB whisper ggml ggml-base ggml-cpu)
  string(TOUPPER "${LIB}" LIB_VAR)
  string(REPLACE "-" "_" LIB_VAR "${LIB_VAR}")
  find_library(
    ${LIB_VAR}_LIBRARY
    NAMES ${LIB}
    PATHS "${WHISPER_LIB_DIR}"
    NO_DEFAULT_PATH
  )
  if(NOT ${LIB_VAR}_LIBRARY)
    message(FATAL_ERROR
      "lib${LIB}.so not found in WHISPER_LIB_DIR=${WHISPER_LIB_DIR}")
  endif()
endforeach()

if(NOT WHISPER_INCLUDE_DIR OR NOT GGML_INCLUDE_DIR)
  message(FATAL_ERROR
    "whisper.h / ggml.h not found under WHISPER_ROOT=${WHISPER_ROOT}")
endif()

message(STATUS "whisper.cpp include : ${WHISPER_INCLUDE_DIR}")
message(STATUS "whisper.cpp library : ${WHISPER_LIBRARY}")


# =========================================================
# stt_node
# =========================================================

add_executable(
  stt_node
  src/stt_node.cpp
)

target_compile_definitions(
  stt_node PRIVATE
  HUMANOID_STT_DEFAULT_MODEL_PATH="${STT_OFFLINE_DIR}/models/ggml-small.bin"
)

target_include_directories(
  stt_node
  PRIVATE
    ${WHISPER_INCLUDE_DIR}
    ${GGML_INCLUDE_DIR}
)

ament_target_dependencies(
  stt_node
  rclcpp
  std_msgs
  humanoid_audio_msgs
)

target_link_libraries(
  stt_node
  ${WHISPER_LIBRARY}
  ${GGML_LIBRARY}
  ${GGML_BASE_LIBRARY}
  ${GGML_CPU_LIBRARY}
  Threads::Threads
)

# The libraries stay in the whisper.cpp build tree; the installed
# executable finds them through its RUNPATH.
set_target_properties(
  stt_node
  PROPERTIES
    BUILD_RPATH "${WHISPER_LIB_DIR}"
    INSTALL_RPATH "${WHISPER_LIB_DIR}"
)


# =========================================================
# Install
# =========================================================

install(
  TARGETS
    stt_node
  DESTINATION
    lib/${PROJECT_NAME}
)

install(PROGRAMS tools/replay_wav.py DESTINATION lib/${PROJECT_NAME} RENAME replay_wav)

install(
  DIRECTORY
    config
    launch
  DESTINATION
    share/${PROJECT_NAME}
)


ament_package()
