
# Layer 05 master package list

```text id="k5n5a2"
# =========================================================
# LAYER 05 — BALANCE / LOCOMOTION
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
ros-humble-control-msgs

# ---- ROS2 CONTROL INTERFACE ----
ros-humble-controller-manager
ros-humble-controller-interface
ros-humble-hardware-interface
ros-humble-realtime-tools
ros-humble-control-toolbox

# ---- CONTROLLERS ----
ros-humble-effort-controllers
ros-humble-joint-trajectory-controller
ros-humble-joint-state-broadcaster
ros-humble-forward-command-controller
ros-humble-joint-limits

# ---- KINEMATICS ----
libeigen3-dev
liborocos-kdl-dev
liborocos-kdl1.5
ros-humble-orocos-kdl
ros-humble-kdl-parser

# ---- DYNAMICS ----
libpinocchio-dev

# ---- NUMERICAL / OPTIMIZATION ----
libblas-dev
liblapack-dev
libqp-oases-dev

# ---- PYTHON ----
python3
python3-dev
python3-numpy
python3-scipy
python3-pytest

# ---- DIAGNOSTICS ----
ros-humble-diagnostic-msgs
ros-humble-diagnostic-updater

# ---- VISUALIZATION ----
ros-humble-rviz2
ros-humble-rqt
ros-humble-rqt-graph
ros-humble-rqt-topic
ros-humble-rqt-console

# ---- BUILD / TEST ----
ros-humble-ament-cmake
ros-humble-ament-cmake-gtest
ros-humble-ament-cmake-pytest
ros-humble-launch
ros-humble-launch-ros
ros-humble-launch-testing
ros-humble-launch-testing-ament-cmake
python3-colcon-common-extensions
python3-rosdep
python3-vcstool
```

---

# Custom Layer 05 packages

```text id="x9k17y"
humanoid_control_interfaces
humanoid_safety_controller
humanoid_posture_controller
humanoid_balance_controller
humanoid_motion_reference
humanoid_gait_generator
humanoid_foot_trajectory
humanoid_whole_body_controller
humanoid_locomotion_controller
humanoid_mpc
```

---