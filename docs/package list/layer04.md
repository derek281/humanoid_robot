
# Layer 04 master package list

```text id="9c5e2h"
# =========================================================
# LAYER 04 — STATE ESTIMATION / STATE PROCESSING
# =========================================================

# ---- ROS 2 CORE ----
ros-humble-ros-base
ros-humble-rclcpp
ros-humble-rclpy
ros-humble-rcl-interfaces

# ---- LIFECYCLE ----
ros-humble-rclcpp-lifecycle
ros-humble-lifecycle-msgs

# ---- STANDARD MESSAGES ----
ros-humble-std-msgs
ros-humble-sensor-msgs
ros-humble-geometry-msgs
ros-humble-nav-msgs

# ---- TF2 ----
ros-humble-tf2
ros-humble-tf2-ros
ros-humble-tf2-msgs
ros-humble-tf2-geometry-msgs
ros-humble-tf2-sensor-msgs

# ---- ROBOT MODEL ----
ros-humble-urdf
ros-humble-urdf-parser-plugin
ros-humble-urdfdom
ros-humble-urdfdom-headers
ros-humble-xacro
ros-humble-robot-state-publisher
ros-humble-joint-state-publisher

# ---- KINEMATICS ----
ros-humble-orocos-kdl
ros-humble-kdl-parser
liborocos-kdl-dev
liborocos-kdl1.5
libeigen3-dev

# ---- STATE ESTIMATION ----
ros-humble-robot-localization
ros-humble-imu-tools

# ---- DIAGNOSTICS ----
ros-humble-diagnostic-msgs
ros-humble-diagnostic-updater

# ---- CUSTOM MESSAGE GENERATION ----
ros-humble-rosidl-default-generators
ros-humble-rosidl-default-runtime
ros-humble-rosidl-typesupport-c
ros-humble-rosidl-typesupport-cpp
ros-humble-rosidl-typesupport-fastrtps-c
ros-humble-rosidl-typesupport-fastrtps-cpp

# ---- REAL-TIME ----
ros-humble-realtime-tools

# ---- VISUALIZATION / DEBUG ----
ros-humble-rviz2
ros-humble-rqt
ros-humble-rqt-graph
ros-humble-rqt-topic
ros-humble-rqt-console

# ---- TESTING ----
ros-humble-ament-cmake
ros-humble-ament-cmake-gtest
ros-humble-ament-cmake-pytest
ros-humble-launch
ros-humble-launch-ros
ros-humble-launch-testing
ros-humble-launch-testing-ament-cmake

# ---- PYTHON ----
python3
python3-dev
python3-numpy
python3-yaml
python3-pytest
```

---

# Custom ASIMOV packages

```text id="jrlx4m"
humanoid_state_interfaces
humanoid_state_processing
humanoid_state_aggregator
humanoid_floating_base_estimator
humanoid_contact_estimator
humanoid_com_estimator
humanoid_support_polygon
```