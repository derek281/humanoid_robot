cmake_minimum_required(VERSION 3.8)
project(humanoid_description)

find_package(ament_cmake REQUIRED)

install(
  DIRECTORY
    urdf
    meshes
    config
    rviz
    launch
  DESTINATION share/${PROJECT_NAME}
)

install(
  PROGRAMS
    tools/export_asimov_mjcf_inventory.py
    tools/validate_asimov_joint_contract.py
    tools/audit_asimov_link_frames.py
    tools/build_asimov_urdf_topology.py
    tools/build_asimov_urdf_joint_frames.py
    tools/build_asimov_urdf_link_properties.py
    tools/export_asimov_compiled_meshes.py
    tools/resolve_asimov_urdf_geometry.py
    tools/generate_asimov_tf_xacro.py
    tools/test_asimov_robot_state_publisher.py
  DESTINATION lib/${PROJECT_NAME}
)

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
