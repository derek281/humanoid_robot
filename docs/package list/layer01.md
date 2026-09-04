# List packages Layer 01

For your offline Docker repository, this is the consolidated list I would collect:

```text
# ===== Ubuntu BASE =====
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

# ===== HARDWARE DISCOVERY =====
usbutils
pciutils
lshw
hwinfo
udev
libudev1
libudev-dev
util-linux

# ===== CAN / SOCKETCAN =====
can-utils
libsocketcan2
libsocketcan-dev

# ===== USB =====
libusb-1.0-0
libusb-1.0-0-dev

# ===== SERIAL =====
libserialport0
libserialport-dev
setserial
minicom
screen

# ===== I2C =====
i2c-tools
libi2c-dev

# ===== GPIO =====
gpiod
libgpiod2
libgpiod-dev

# ===== NETWORK =====
iproute2
net-tools
ethtool
network-manager
network-manager-dev
libnl-3-200
libnl-3-dev
libnl-genl-3-200
libnl-genl-3-dev

# ===== TIME SYNCHRONIZATION =====
chrony
linuxptp

# ===== REAL-TIME / CPU =====
linux-tools-common
linux-tools-generic
linux-headers-generic
libnuma1
libnuma-dev
numactl
cpufrequtils

# ===== HARDWARE MONITORING =====
lm-sensors
hwdata
smartmontools

# ===== DEBUGGING =====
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

# ===== C/C++ =====
libstdc++-12-dev
libgcc-12-dev
libboost-dev
libboost-system-dev
libboost-thread-dev
libyaml-cpp-dev
libeigen3-dev

# ===== PYTHON =====
python3
python3-dev
python3-pip
python3-venv
python3-setuptools
python3-wheel
python3-numpy
python3-yaml

# ===== ROS 2 HUMBLE =====
ros-humble-ros-base
ros-humble-rclcpp
ros-humble-rclpy
ros-humble-rcl-interfaces
ros-humble-rclcpp-lifecycle
ros-humble-lifecycle-msgs
ros-humble-std-msgs
ros-humble-sensor-msgs
ros-humble-geometry-msgs
ros-humble-diagnostic-msgs
ros-humble-diagnostic-updater
ros-humble-tf2
ros-humble-tf2-ros
```
