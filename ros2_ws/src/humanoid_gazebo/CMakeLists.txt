cmake_minimum_required(VERSION 3.8)

project(humanoid_gazebo)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(
    -Wall
    -Wextra
    -Wpedantic
  )
endif()

find_package(ament_cmake REQUIRED)

set(
  HUMANOID_GAZEBO_RESOURCE_DIRECTORIES

  launch
  urdf
  worlds
  config
  models
  rviz
)

foreach(resource_directory
    IN LISTS HUMANOID_GAZEBO_RESOURCE_DIRECTORIES)

  if(EXISTS
      "${CMAKE_CURRENT_SOURCE_DIR}/${resource_directory}")

    install(
      DIRECTORY
        "${resource_directory}"

      DESTINATION
        "share/${PROJECT_NAME}"
    )

  endif()

endforeach()

if(BUILD_TESTING)

  find_package(ament_lint_auto REQUIRED)

  set(
    ament_cmake_copyright_FOUND
    TRUE
  )

  set(
    ament_cmake_cpplint_FOUND
    TRUE
  )

  ament_lint_auto_find_test_dependencies()

endif()

ament_package()
