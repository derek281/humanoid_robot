Humanoid Jetson Orin NX bringup + compute telemetry patch

Adds to the authoritative jetson_orin_nx.launch.py:
  enable_jetson_compute:=true
  jetson_compute_rate_hz:=2.0
  /jetson_compute_monitor
  /humanoid/compute/jetson

The compute monitor receives the same hardware_mode value as the Jetson bringup:
  hardware_mode:=virtual  -> monitor mode virtual
  hardware_mode:=physical -> monitor mode physical

Prerequisite:
  humanoid_compute package with jetson_compute_monitor executable must already be installed/built.

Apply:
  python3 jetson_orin_nx_compute_patch/apply_patch.py

Then rebuild:
  cd ~/robot_project/humanoid_robot/ros2_ws
  source /opt/ros/humble/setup.bash
  colcon build --packages-select humanoid_compute humanoid_bringup
  source install/setup.bash

Validate:
  ros2 launch humanoid_bringup jetson_orin_nx.launch.py --show-args

Expected new args:
  enable_jetson_compute
  jetson_compute_rate_hz
