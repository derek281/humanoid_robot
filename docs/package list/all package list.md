
## A. Ubuntu system / development

```text
build-essential
gcc
g++
make
cmake
pkg-config

git
curl
wget
ca-certificates
software-properties-common
apt-transport-https

usbutils
pciutils
lshw
hwinfo
udev
libudev1
libudev-dev
util-linux

can-utils
libsocketcan2
libsocketcan-dev

libusb-1.0-0
libusb-1.0-0-dev

libserialport0
libserialport-dev
setserial
minicom
screen

i2c-tools
libi2c-dev

gpiod
libgpiod2
libgpiod-dev

iproute2
net-tools
ethtool
network-manager
network-manager-dev
libnl-3-200
libnl-3-dev
libnl-genl-3-200
libnl-genl-3-dev

chrony
linuxptp

linux-tools-common
linux-tools-generic
linux-headers-generic

libnuma1
libnuma-dev
numactl
cpufrequtils

lm-sensors
hwdata
smartmontools

gdb
gdbserver
strace
ltrace
valgrind

procps
htop
sysstat
iotop
lsof
```

## B. C/C++ libraries

```text
libstdc++-12-dev
libgcc-12-dev

libboost-dev
libboost-system-dev
libboost-thread-dev

libyaml-cpp-dev
libeigen3-dev

liborocos-kdl-dev
liborocos-kdl1.5

libblas-dev
liblapack-dev
libqp-oases-dev

libpinocchio-dev

libopencv-dev
libpcl-dev
pcl-tools
```

---

# C. Python

```text
python3
python3-dev
python3-pip
python3-venv
python3-setuptools
python3-wheel

python3-numpy
python3-yaml
python3-scipy
python3-pytest
python3-opencv
python3-pandas
python3-matplotlib
python3-jsonschema

python3-colcon-common-extensions
python3-rosdep
python3-vcstool
```

---

# D. ROS 2 Humble — Core

```text
ros-humble-ros-base

ros-humble-rclcpp
ros-humble-rclpy
ros-humble-rcl-interfaces
ros-humble-rclcpp-components
ros-humble-rclcpp-lifecycle
ros-humble-lifecycle-msgs
```

---

# E. ROS 2 — Messages

```text
ros-humble-std-msgs
ros-humble-sensor-msgs
ros-humble-geometry-msgs
ros-humble-nav-msgs
ros-humble-action-msgs
ros-humble-visualization-msgs
ros-humble-diagnostic-msgs
ros-humble-diagnostic-updater
ros-humble-vision-msgs
```

---

# F. ROS 2 — TF / Robot Description

```text
ros-humble-tf2
ros-humble-tf2-ros
ros-humble-tf2-msgs
ros-humble-tf2-geometry-msgs
ros-humble-tf2-sensor-msgs

ros-humble-urdf
ros-humble-urdf-parser-plugin
ros-humble-urdfdom
ros-humble-urdfdom-headers
ros-humble-xacro
ros-humble-robot-state-publisher
```

---

# G. ROS 2 — ros2_control

```text
ros-humble-ros2-control
ros-humble-ros2-controllers
ros-humble-controller-manager
ros-humble-hardware-interface
ros-humble-controller-interface
ros-humble-transmission-interface

ros-humble-joint-state-broadcaster
ros-humble-joint-trajectory-controller
ros-humble-forward-command-controller
ros-humble-effort-controllers

ros-humble-control-msgs
ros-humble-control-toolbox
ros-humble-realtime-tools
ros-humble-joint-limits
```

---

# H. ROS 2 — State estimation

```text
ros-humble-orocos-kdl
ros-humble-kdl-parser

ros-humble-robot-localization
ros-humble-imu-tools
```

---

# I. ROS 2 — Camera / Image

```text
ros-humble-image-transport
ros-humble-image-transport-plugins
ros-humble-compressed-image-transport
ros-humble-theora-image-transport

ros-humble-cv-bridge
ros-humble-camera-info-manager
ros-humble-image-proc
ros-humble-image-view

ros-humble-depth-image-proc
```

---

# J. ROS 2 — Point Cloud / 3D

```text
ros-humble-pcl-ros
ros-humble-pcl-conversions
```

---

# K. ROS 2 — SLAM

```text
ros-humble-rtabmap
ros-humble-rtabmap-ros
ros-humble-slam-toolbox
```

---

# L. ROS 2 — Navigation2

```text
ros-humble-navigation2
ros-humble-nav2-bringup

ros-humble-nav2-core
ros-humble-nav2-common
ros-humble-nav2-util
ros-humble-nav2-msgs

ros-humble-nav2-planner
ros-humble-nav2-controller
ros-humble-nav2-smoother

ros-humble-nav2-behavior-tree
ros-humble-nav2-behaviors
ros-humble-nav2-bt-navigator

ros-humble-nav2-waypoint-follower
ros-humble-nav2-lifecycle-manager

ros-humble-nav2-costmap-2d
ros-humble-nav2-map-server
ros-humble-nav2-amcl
ros-humble-nav2-rviz-plugins
```

---

# M. ROS 2 — LiDAR

```text
ros-humble-laser-geometry
ros-humble-pointcloud-to-laserscan
```

---

# N. ROS 2 — Visualization

```text
ros-humble-rviz2

ros-humble-rqt
ros-humble-rqt-graph
ros-humble-rqt-topic
ros-humble-rqt-console
```

---

# O. ROS 2 — Build / Test

```text
ros-humble-ament-cmake
ros-humble-ament-cmake-gtest
ros-humble-ament-cmake-pytest

ros-humble-launch
ros-humble-launch-ros
ros-humble-launch-testing
ros-humble-launch-testing-ament-cmake
```

---

# P. Camera-specific packages

### Intel RealSense — only if you actually use RealSense

```text
ros-humble-realsense2-camera
ros-humble-realsense2-description

librealsense2
librealsense2-dev
librealsense2-utils
```
---

---

# R. AI / speech software

```text
PyTorch
ONNX
TensorRT
Whisper / faster-whisper
Piper
```

---

# S. Custom ASIMOV packages

```text
humanoid_description

humanoid_encos_interfaces
humanoid_encos_driver
humanoid_imu_driver
humanoid_sensor_driver

humanoid_ros2_control
humanoid_encos_hardware
humanoid_control_interfaces
humanoid_control_bringup

humanoid_state_interfaces
humanoid_state_processing
humanoid_state_aggregator
humanoid_floating_base_estimator
humanoid_contact_estimator
humanoid_com_estimator
humanoid_support_polygon

humanoid_safety_controller
humanoid_posture_controller
humanoid_balance_controller
humanoid_motion_reference
humanoid_gait_generator
humanoid_foot_trajectory
humanoid_whole_body_controller
humanoid_locomotion_controller
humanoid_mpc

humanoid_camera_bringup
humanoid_image_processing
humanoid_depth_processing
humanoid_pointcloud_processing
humanoid_visual_odometry
humanoid_slam
humanoid_perception
humanoid_perception_interfaces
humanoid_perception_bringup

humanoid_navigation_interfaces
humanoid_navigation_adapter
humanoid_navigation_bringup
humanoid_global_planner
humanoid_local_navigation
humanoid_footstep_planner
humanoid_waypoint_manager
humanoid_behavior_manager
humanoid_recovery_manager

humanoid_ai_interfaces
humanoid_ai_bringup
humanoid_semantic_perception
humanoid_task_planner
humanoid_ai_behavior
humanoid_llm_interface
humanoid_speech_recognition
humanoid_speech_synthesis
humanoid_mission_manager
humanoid_ai_diagnostics
```

---

# T. Vendor-specific software


```text
ENCOS Linux SDK
ENCOS CAN protocol
ENCOS actuator configuration tools
ENCOS firmware/update tools
ENCOS actuator parameter documentation

IMU vendor SDK
IMU vendor driver
IMU firmware/configuration tools

Camera vendor SDK
LiDAR vendor SDK/driver

BMS SDK
BMS protocol
BMS Linux driver
BMS ROS 2 driver            
```

---

