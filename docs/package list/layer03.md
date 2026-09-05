
# Layer 03 master package list


```text id="v2y4kg"
# =========================================================
# LAYER 03 - ROS 2 CONTROL
# =========================================================

# ---- ROS 2 CONTROL CORE ----
ros-humble-ros2-control
ros-humble-ros2-controllers
ros-humble-controller-manager
ros-humble-hardware-interface
ros-humble-controller-interface
ros-humble-transmission-interface

# ---- CONTROLLERS ----
ros-humble-joint-state-broadcaster
ros-humble-joint-trajectory-controller
ros-humble-forward-command-controller
ros-humble-effort-controllers

# ---- CONTROL ----
ros-humble-control-msgs
ros-humble-control-toolbox
ros-humble-realtime-tools
ros-humble-joint-limits

# ---- ROBOT DESCRIPTION ----
ros-humble-urdf
ros-humble-urdf-parser-plugin
ros-humble-urdfdom
ros-humble-urdfdom-headers
ros-humble-xacro
ros-humble-robot-state-publisher

# ---- LIFECYCLE ----
ros-humble-rclcpp-lifecycle
ros-humble-lifecycle-msgs

# ---- ROS CORE ----
ros-humble-rclcpp
ros-humble-rclpy
ros-humble-rcl-interfaces
ros-humble-std-msgs
ros-humble-sensor-msgs
ros-humble-diagnostic-msgs
ros-humble-diagnostic-updater

# ---- LAUNCH / TESTING ----
ros-humble-launch
ros-humble-launch-ros
ros-humble-launch-testing
ros-humble-launch-testing-ament-cmake
ros-humble-ament-cmake
ros-humble-ament-cmake-gtest
ros-humble-ament-cmake-pytest

# ---- BUILD TOOLS ----
python3-colcon-common-extensions
python3-rosdep
python3-vcstool

# ---- SYSTEM BUILD ----
build-essential
cmake
pkg-config
python3-dev
```

---

# Custom packages you must create



```text
humanoid_description
humanoid_ros2_control
humanoid_encos_hardware
humanoid_control_interfaces
humanoid_control_bringup
```
