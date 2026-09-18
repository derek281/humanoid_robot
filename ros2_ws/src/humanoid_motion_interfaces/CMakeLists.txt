cmake_minimum_required(VERSION 3.8)

project(humanoid_motion_interfaces)

find_package(
  ament_cmake
  REQUIRED
)

find_package(
  rosidl_default_generators
  REQUIRED
)

rosidl_generate_interfaces(
  ${PROJECT_NAME}

  "srv/ListPoses.srv"
  "srv/GetPose.srv"
  "srv/SavePose.srv"
  "srv/DeletePose.srv"

  "srv/ListActions.srv"
  "srv/GetAction.srv"
  "srv/SaveAction.srv"
  "srv/DeleteAction.srv"

  "srv/ResolveAction.srv"
  "srv/GetMotionLibraryStatus.srv"

  "srv/StartAction.srv"
  "srv/StopAction.srv"
)

ament_export_dependencies(
  rosidl_default_runtime
)

ament_package()
