# humanoid_realsense — Layer 02-03

Complete ROS 2 integration package for the humanoid robot's Intel RealSense RGB-D camera.
It deliberately **does not reimplement Intel's camera driver**: the official
`realsense2_camera` node remains the hardware driver, while this package freezes the humanoid
camera contract, launch/configuration, health semantics, reset wrapper, and acceptance gate.

## 1. Copy into the robot workspace

```bash
cd ~/robot_project/humanoid_robot/src
cp -a /path/to/humanoid_realsense .
```

## 2. Install dependencies

Install a ROS 2 distribution supported by the current RealSense wrapper, then install/build a
matching `librealsense2` + `realsense2_camera` pair. Do not mix multiple librealsense installs.

Verify the camera first:

```bash
rs-enumerate-devices
```

## 3. Build

```bash
cd ~/robot_project/humanoid_robot
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install --packages-select humanoid_realsense
source install/setup.bash
```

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

## 10. Closure warning

This package is implementation-complete as a software scaffold, but **Layer 02-03 is not closed**
until tested on the robot's real camera and host. The deterministic runtime gate validates ROS
interfaces; it does not substitute for USB, thermal, mounting, calibration, or physical depth-
quality qualification.
