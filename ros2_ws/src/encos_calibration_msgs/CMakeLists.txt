cmake_minimum_required(VERSION 3.8)

project(encos_calibration_msgs)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(
    -Wall
    -Wextra
    -Wpedantic
  )
endif()

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/CalibrationJointRecord.msg"
  "msg/CalibrationDatabaseState.msg"
  "msg/CalibrationStatus.msg"
  "msg/CalibrationEvent.msg"

    "srv/GetCalibrationStatus.srv"
  "srv/GetCalibrationDatabase.srv"
  "srv/StartCalibrationSession.srv"
  "srv/EndCalibrationSession.srv"
  "srv/ApplyCalibrationStep.srv"
  "srv/SaveCalibrationDatabase.srv"
  "srv/CreateCalibrationBackup.srv"
  "srv/RestoreCalibrationBackup.srv"
  "srv/RollbackCalibrationDatabase.srv"
  "srv/ResetCalibrationJoint.srv"
DEPENDENCIES
    std_msgs
)

ament_export_dependencies(
  rosidl_default_runtime
)

ament_package()
