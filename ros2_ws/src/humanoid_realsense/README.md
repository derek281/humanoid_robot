# humanoid_realsense — Layer 02-03

Complete ROS 2 integration package for the humanoid robot's Intel RealSense RGB-D camera.
It deliberately **does not reimplement Intel's camera driver**: the official
`realsense2_camera` node remains the hardware driver, while this package freezes the humanoid
camera contract, launch/configuration, health semantics, reset wrapper, and acceptance gate.

## 1. Open the robot workspace

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source /opt/ros/humble/setup.bash
```

## 2. Install dependencies

This workspace vendors `realsense2_camera`. Its [CMake configuration](../realsense-ros/realsense2_camera/CMakeLists.txt) requires librealsense **2.59.0 or later**. Make the matching SDK available to CMake before building. The WSL build for this chapter used SDK 2.59.2 staged under `ros2_ws/build/_realsense_sdk`. On the Jetson, use an SDK built for its architecture.

Verify the camera first:

```bash
rs-enumerate-devices
```

On WSL, if you use the staged SDK, run the following from `ros2_ws` after sourcing Humble and before building. Keep the staged SDK directory because the built camera library links to it.

```bash
export CMAKE_PREFIX_PATH="$PWD/build/_realsense_sdk/opt/ros/humble${CMAKE_PREFIX_PATH:+:$CMAKE_PREFIX_PATH}"
```

## 3. Build

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source /opt/ros/humble/setup.bash
PYTHONNOUSERSITE=1 colcon build --symlink-install --packages-up-to humanoid_realsense
source install/setup.bash
ros2 pkg prefix realsense2_camera
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest -q src/humanoid_realsense/test/test_contract.py
```

All eight contract tests passed. A localhost ROS test fed synthetic color, depth, aligned depth, and camera-info messages to the installed supervisor. Health went from healthy to unhealthy when aligned depth stopped and returned to healthy when it resumed.
## 4. Discover and lock the physical camera

```bash
rs-enumerate-devices -s
```

Record the model, serial, firmware, and USB connection. Production launch should pass the exact
serial number so a second RealSense cannot silently become the authoritative camera.

## 5. Launch baseline Layer 02-03

```bash
ros2 launch humanoid_realsense layer02_03_realsense.launch.py \
  serial_no:="_YOUR_SERIAL_HERE" \
  device_type:=d435i
```

The leading underscore on `serial_no` is accepted by the upstream RealSense launch convention
and prevents a numeric-only serial from being interpreted as an integer.

Baseline canonical topics:

```text
/camera/color/image_raw
/camera/color/camera_info
/camera/depth/image_raw
/camera/depth/camera_info
/camera/aligned_depth_to_color/image_raw
/diagnostics
/tf_static
```

Optional point cloud:

```bash
ros2 launch humanoid_realsense layer02_03_realsense.launch.py \
  serial_no:="_YOUR_SERIAL_HERE" \
  enable_pointcloud:=true
```

Optional D435i/D455 camera IMU:

```bash
ros2 launch humanoid_realsense layer02_03_realsense.launch.py \
  serial_no:="_YOUR_SERIAL_HERE" \
  enable_imu:=true
```

The camera IMU is auxiliary; the robot's authoritative body IMU remains Layer 02-05.

## 6. Supervisor status

```bash
ros2 service call /realsense/get_status std_srvs/srv/Trigger
ros2 topic echo /diagnostics
```

Hardware reset wrapper:

```bash
ros2 service call /realsense/hw_reset std_srvs/srv/Trigger
```

## 7. Deterministic runtime acceptance

```bash
ros2 launch humanoid_realsense layer02_03_realsense_acceptance.launch.py \
  serial_no:="_YOUR_SERIAL_HERE" \
  device_type:=d435i
```

The acceptance process exits 0 after consecutive healthy supervisor summaries, or nonzero on
timeout. For a broader CLI audit:

```bash
bash src/humanoid_realsense/scripts/check_realsense_device.sh
```

## 8. Important ownership rules

- URDF / `robot_state_publisher` owns `base_link -> camera_link`.
- `realsense2_camera` owns camera-internal sensor/optical TF.
- Do not create a second static publisher for the same transform.
- Layer 02-03 publishes calibrated sensor data; Layer 06 owns perception/SLAM.
- Raw RealSense depth remains Z16/ROS `16UC1`; convert to float meters in a processing layer only if a consumer requires it.
- Point cloud and aligned depth are derived driver outputs, not additional physical sensors.

## 9. Baseline source rationale

The uploaded Intel D400 datasheet documents D435/D435i stereo depth processing in the D4 ASIC,
USB transport, Z16 depth, D435i IMU, 30 FPS simultaneous RGB/depth usage, calibration, thermal,
and depth-quality constraints. The current upstream ROS wrapper defines the ROS 2 launch
parameters, topics, diagnostics, TF, reset service, alignment, and point-cloud behavior.

## 10. Physical acceptance

Live camera and Jetson qualification remains pending. Follow the [Chapter 01-03 camera acceptance procedure](../../../README.md#chapter-01-03-live-camera-acceptance) to verify USB detection and live streams. Record stream stability and recovery, mounting, calibration, and depth quality against the physical setup.
