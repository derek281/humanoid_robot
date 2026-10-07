cmake_minimum_required(VERSION 3.8)

project(humanoid_perception_msgs)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(builtin_interfaces REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/FaceDetection.msg"
  "msg/FaceDetectionArray.msg"
  "msg/FaceObservation.msg"
  "msg/FaceObservationArray.msg"
  "msg/FaceReadiness.msg"
  "srv/CreateFacePerson.srv"
  "srv/EnrollFace.srv"
  "srv/SetFacePersonEnabled.srv"
  "srv/RevokeFaceEmbedding.srv"
  "srv/GetFaceDatabaseInfo.srv"
  DEPENDENCIES
    builtin_interfaces
    std_msgs
)

ament_export_dependencies(
  rosidl_default_runtime
)

ament_package()
