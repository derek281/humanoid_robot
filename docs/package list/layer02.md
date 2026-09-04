# Layer 02 master package list

For your offline repository, the **Layer 02 baseline** should therefore contain:

```text
# =========================================================
# LAYER 02 - DRIVERS
# =========================================================

# ---- ROS 2 CORE ----
ros-humble-ros-base
ros-humble-rclcpp
ros-humble-rclpy
ros-humble-rcl-interfaces
ros-humble-rclcpp-components

# ---- ROS 2 LIFECYCLE ----
ros-humble-rclcpp-lifecycle
ros-humble-lifecycle-msgs

# ---- ROS 2 MESSAGES ----
ros-humble-std-msgs
ros-humble-sensor-msgs
ros-humble-geometry-msgs

# ---- ROS 2 DIAGNOSTICS ----
ros-humble-diagnostic-msgs
ros-humble-diagnostic-updater

# ---- TF ----
ros-humble-tf2
ros-humble-tf2-ros
ros-humble-tf2-msgs

# ---- CAN / ENCOS BACKEND ----
can-utils
libsocketcan2
libsocketcan-dev

# ---- USB ----
libusb-1.0-0
libusb-1.0-0-dev
libudev1
libudev-dev

# ---- SERIAL ----
libserialport0
libserialport-dev

# ---- I2C ----
i2c-tools
libi2c-dev

# ---- GPIO ----
gpiod
libgpiod2
libgpiod-dev

# ---- C/C++ ----
build-essential
cmake
pkg-config
libstdc++-12-dev
libgcc-12-dev
libboost-dev
libboost-system-dev
libboost-thread-dev
libyaml-cpp-dev
libeigen3-dev

# ---- PYTHON ----
python3
python3-dev
python3-pip
python3-setuptools
python3-wheel
python3-venv
python3-numpy
python3-yaml

# ---- ROS BUILD ----
python3-colcon-common-extensions
python3-rosdep
python3-vcstool

# ---- DEBUGGING ----
gdb
gdbserver
strace
ltrace
valgrind
```

---

# 21. Source packages you must collect separately

These are **not guaranteed to exist as Ubuntu/ROS `.deb` packages**:

```text
=========================================================
ENCOS
=========================================================

ENCOS Linux SDK
ENCOS CAN library
ENCOS protocol documentation
ENCOS actuator configuration utility
ENCOS firmware utility
ENCOS firmware

=========================================================
IMU
=========================================================

IMU vendor SDK
IMU vendor Linux driver
IMU ROS 2 driver

=========================================================
ENCODER - if external
=========================================================

encoder vendor SDK
encoder Linux driver
encoder ROS 2 driver

=========================================================
BMS - if applicable
=========================================================

BMS SDK
BMS protocol
BMS Linux driver
BMS ROS 2 driver
```

---

