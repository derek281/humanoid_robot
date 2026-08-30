cmake_minimum_required(VERSION 3.8)

project(humanoid_audio_msgs)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}

  "msg/AudioFrame.msg"
  "msg/DirectionOfArrival.msg"

  "srv/MicrophoneStatus.srv"

    "msg/SpeakerState.msg"
  "srv/SpeakerStatus.srv"
  "srv/SetSpeakerGain.srv"
  "srv/SetSpeakerMute.srv"
DEPENDENCIES
    std_msgs
)

ament_export_dependencies(
  rosidl_default_runtime
)

ament_package()
