cmake_minimum_required(VERSION 3.8)
project(encos_interfaces)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/ActuatorState.msg"
  "msg/ActuatorStateArray.msg"
  "msg/DriverState.msg"
  "msg/CanBusState.msg"
  "msg/CanBusStateArray.msg"
  "msg/FaultEvent.msg"
  "srv/RecoverFaults.srv"
  "srv/QueryActuator.srv"
  "srv/SetCanId.srv"
  "srv/SetCommunicationMode.srv"
  "srv/SetZero.srv"
  DEPENDENCIES std_msgs
)

ament_export_dependencies(rosidl_default_runtime)
ament_package()
