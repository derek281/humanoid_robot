cmake_minimum_required(VERSION 3.8)
project(humanoid_skill_interfaces)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/SkillCommand.msg"
  "msg/SkillConfirmation.msg"
  "msg/TaskRecord.msg"
  "srv/DecideSkillConfirmation.srv"
  "srv/GetPendingConfirmations.srv"
  "srv/GetTaskMemory.srv"
  "srv/UpdateTaskMemory.srv"
  DEPENDENCIES std_msgs
)

ament_export_dependencies(rosidl_default_runtime)
ament_package()
