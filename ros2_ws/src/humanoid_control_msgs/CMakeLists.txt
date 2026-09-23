cmake_minimum_required(VERSION 3.8)
project(humanoid_control_msgs)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(builtin_interfaces REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/FallState.msg"
  "msg/PowerState.msg"
  "msg/HumanoidState.msg"
  "msg/JointImpedanceCommand.msg"
  "msg/JointPositionCorrection.msg"
  "msg/PelvisImuState.msg"
  "msg/ContactState.msg"
  "msg/ComState.msg"
  "msg/OdomComState.msg"
  "msg/SupportPolygonState.msg"
  "msg/StabilityState.msg"
  "msg/StandingReferenceState.msg"
  "msg/StandingBalanceCommand.msg"
  "msg/GatedStandingBalanceCommand.msg"
  "msg/FloatingBaseState.msg"
  DEPENDENCIES
    builtin_interfaces
    geometry_msgs
    std_msgs
)

ament_export_dependencies(rosidl_default_runtime)

# Install the canonical ASIMOV v1 joint-order contract so runtime packages
# can load one shared hardware-independent ordering definition.
install(
  DIRECTORY config
  DESTINATION share/${PROJECT_NAME}
)


ament_package()
