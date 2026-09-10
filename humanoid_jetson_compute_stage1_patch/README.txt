Humanoid Jetson Compute Stage 1

PURPOSE
-------
Close the canonical telemetry path:

Jetson:
  /jetson_compute_monitor
      -> /humanoid/compute/jetson [std_msgs/msg/String]

WinDev:
  /dashboard_jetson_compute_snapshot_bridge
      -> /tmp/humanoid_dashboard/jetson_compute.json

CURRENT WSL / VIRTUAL TEST
--------------------------
On WinDev/WSL, tegrastats is expected to be absent.
Run the monitor in virtual mode.

INSTALL
-------
cd ~/robot_project/humanoid_robot
unzip ~/Downloads/humanoid_jetson_compute_stage1_patch.zip

python3 \
  humanoid_jetson_compute_stage1_patch/apply_stage1.py

BUILD
-----
cd ~/robot_project/humanoid_robot/ros2_ws
source /opt/ros/humble/setup.bash

colcon build \
  --packages-select \
  humanoid_compute \
  humanoid_dashboard_bridge

source install/setup.bash

RUN VIRTUAL COMPUTE PRODUCER
----------------------------
export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

ros2 run \
  humanoid_compute \
  jetson_compute_monitor \
  --ros-args \
  -p mode:=virtual \
  -p publish_rate_hz:=2.0

VALIDATE
--------
ros2 topic info \
  /humanoid/compute/jetson \
  --verbose

ros2 topic echo \
  /humanoid/compute/jetson \
  --once

ros2 topic hz \
  /humanoid/compute/jetson

WINDEV BRIDGE
-------------
Restart the normal WinDev dashboard bringup, or manually run:

ros2 run \
  humanoid_dashboard_bridge \
  dashboard_jetson_compute_snapshot_bridge

Then:

ros2 node info \
  /dashboard_jetson_compute_snapshot_bridge

cat \
  /tmp/humanoid_dashboard/jetson_compute.json \
  | python3 -m json.tool

REAL JETSON LATER
-----------------
On the real Jetson, verify:
  which tegrastats

Then run:
  ros2 run humanoid_compute jetson_compute_monitor \
    --ros-args -p mode:=physical -p publish_rate_hz:=2.0

In physical mode the same topic is used, so WinDev requires no
topic change.
