# Component 02-03 — RealSense Camera Driver: Nodes, Topics and Interfaces

## Implementation status

```text
Implementation: official RealSense ROS 2 driver + project-owned supervisor
Vendor node: /camera
Project node: /realsense_supervisor_node
Package: humanoid_realsense
Physical acceptance: PENDING real camera/Jetson validation
```

## Responsibility boundary

Layer 02-03 owns device discovery, USB/firmware/stream setup, calibrated RGB-D acquisition,
camera-internal TF, timestamps, alignment, optional point cloud, optional camera IMU,
reconnect handling, and runtime diagnostics. It does not own object detection, SLAM,
semantic perception, robot localization, navigation, or sensor fusion.

## Driver path

```text
Intel RealSense D400-series camera
  -> camera firmware / D4 depth processor
  -> USB 3.x
  -> librealsense2
  -> realsense2_camera
  -> canonical /camera/* ROS 2 interface
  -> Layer 06 consumers
```

The D4 ASIC computes stereo depth in the camera; Layer 02-03 consumes the resulting native
Z16 depth stream instead of re-implementing stereo matching on the host.

## Canonical topics

```text
/camera/color/image_raw                       sensor_msgs/msg/Image
/camera/color/camera_info                     sensor_msgs/msg/CameraInfo
/camera/depth/image_raw                       sensor_msgs/msg/Image
/camera/depth/camera_info                     sensor_msgs/msg/CameraInfo
/camera/aligned_depth_to_color/image_raw      sensor_msgs/msg/Image
/camera/aligned_depth_to_color/camera_info    sensor_msgs/msg/CameraInfo
/camera/depth/points                          sensor_msgs/msg/PointCloud2       optional
/camera/imu                                   sensor_msgs/msg/Imu               optional
/diagnostics                                  diagnostic_msgs/msg/DiagnosticArray
/tf_static                                    tf2_msgs/msg/TFMessage
```

The upstream ROS wrapper publishes `/camera/depth/image_rect_raw` and
`/camera/depth/color/points`; the integration launch remaps them to
`/camera/depth/image_raw` and `/camera/depth/points` without republishing/copying image data.

## Services

```text
/camera/hw_reset                 std_srvs/srv/Empty                 upstream vendor service
/camera/device_info              realsense2_camera_msgs/srv/DeviceInfo
/realsense/get_status            std_srvs/srv/Trigger               project supervisor
/realsense/hw_reset              std_srvs/srv/Trigger               project wrapper
```

## Baseline operating profile

```text
Color:          1280x720 @ 30 Hz, RGB8
Depth:          848x480 @ 30 Hz, Z16 -> ROS 16UC1
Sync:           enabled
Aligned depth:  enabled
Point cloud:    disabled by default; enable per consumer
Camera IMU:     disabled by default; Layer 02-05 remains primary robot IMU
TF:             static camera-internal TF enabled
Diagnostics:    1.0 s
```

## TF ownership

```text
robot_state_publisher / URDF:
    base_link -> camera_link

realsense2_camera:
    camera_link -> camera_color_frame -> camera_color_optical_frame
    camera_link -> camera_depth_frame -> camera_depth_optical_frame
    optional camera IMU frames
```

No duplicate publisher may own `base_link -> camera_link`.

## Health semantics

The supervisor treats the following as hard errors after startup grace:

```text
missing/stale required stream
zero timestamps
non-monotonic timestamps
wrong RGB/depth encoding
wrong configured image dimensions
invalid CameraInfo focal/projection values
empty image payload
non-finite IMU motion values when IMU is required
```

Low frame rate is a WARN in the project supervisor; the upstream RealSense diagnostics also
publish measured-versus-expected stream frequency and camera temperatures.

## Acceptance state

The package provides a deterministic ROS runtime gate, but it must not be marked CLOSED until
real hardware confirms the serial/model, USB 3.x topology, supported profiles, firmware/SDK
compatibility, TF, sustained 30 Hz streams, reconnect behavior, thermal behavior, physical
mounting, and depth-quality requirements.
