
# humanoid_slam RViz2 Configuration

This directory contains RViz2 display configurations for the `humanoid_slam` package.

## Purpose

RViz2 configurations in this directory will be used to visualize and validate:

- The custom mobile robot and later the humanoid robot
- The ROS 2 TF tree
- 2D LiDAR scans
- The SLAM Toolbox occupancy map
- Robot odometry and pose
- RGB camera images
- Depth-camera data
- RGB-D point clouds
- RTAB-Map 3D mapping outputs
- Navigation paths and costmaps in later stages

RViz2 is a visualization and debugging tool. It does not own the robot state, SLAM map, odometry, or TF transforms.

## Planned configuration file

The primary planned file is:

```text
humanoid_slam.rviz
```

The operational configuration will be saved after the required robot, sensor, TF, and SLAM topics are available.

Do not create an empty or misleading `.rviz` placeholder file.

## Fixed-frame policy

The normal fixed frame for mapping and global visualization will be:

```text
map
```

Before global SLAM is active, temporary sensor-validation profiles may use:

```text
odom
```

or:

```text
base_link
```

The selected fixed frame must exist in TF.

Changing the RViz fixed frame does not repair an incorrect TF tree.

## Canonical TF tree

The expected mobile-robot TF structure is:

```text
map
└── odom
    └── base_link
        ├── lidar_link
        ├── imu_link
        └── camera_link
            ├── camera_color_optical_frame
            └── camera_depth_optical_frame
```

The future humanoid robot will add its body and head joint frames while preserving the global chain:

```text
map → odom → base_link
```

## Canonical topics

The RViz configuration should use the official humanoid SLAM topics:

- `/lidar/scan`
- `/odom`
- `/imu/data`
- `/camera/color/image_raw`
- `/camera/depth/image_raw`
- `/camera/color/camera_info`
- `/map`
- `/map_metadata`
- `/tf`
- `/tf_static`

RTAB-Map-specific displays may use namespaced topics such as:

- `/rtabmap/odom`
- `/rtabmap/cloud_map`
- `/rtabmap/grid_map`

## Planned RViz2 displays

The operational configuration may contain:

### Grid

Provides a visual ground plane and scale reference.

### RobotModel

Displays the custom robot from `robot_description`.

### TF

Displays frame names, axes, and transform relationships.

### LaserScan

Displays:

```text
/lidar/scan
```

using:

```text
lidar_link
```

### Map

Displays:

```text
/map
```

using:

```text
map
```

### Odometry

Displays:

```text
/odom
```

with:

```text
header.frame_id: odom
child_frame_id: base_link
```

### Image

Displays the RGB image:

```text
/camera/color/image_raw
```

### PointCloud2

Displays RGB-D or RTAB-Map point-cloud output.

Example:

```text
/rtabmap/cloud_map
```

### Path

Displays a robot trajectory, navigation path, or SLAM trajectory when an appropriate topic exists.

## Visualization acceptance rules

A display is useful only when its underlying ROS data is correct.

The RViz configuration must not be used to conceal:

- Incorrect sensor frames
- Incorrect optical-frame orientation
- Incorrect map scale
- Duplicate TF publishers
- Misaligned LiDAR and map data
- Incorrect depth scale
- Invalid timestamps
- Broken odometry
- Multiple authoritative maps

Do not apply arbitrary manual offsets in RViz to make incorrect data appear aligned.

Fix the source URDF, TF, timestamp, calibration, or algorithm configuration instead.

## Simulation-time rule

During Gazebo simulation, RViz2 must use simulation time:

```text
use_sim_time: true
```

During real-robot operation:

```text
use_sim_time: false
```

The launch profile should control this setting.

## Portability rule

The saved RViz configuration must not contain user-specific paths such as:

- `/home/<user>/...`
- `/root/...`
- `/mnt/c/...`
- `/mnt/d/...`
- `C:\...`
- `D:\...`

The configuration must remain usable on:

- WSL2
- Jetson Orin NX Docker
- NanoPC-T6 Docker
- Other developers’ Ubuntu computers

## Saving procedure

The final operational configuration should be saved from RViz2 using:

```text
File → Save Config As
```

Save it to the package source path:

```text
humanoid_slam/rviz/humanoid_slam.rviz
```

After saving:

1. Review the file for absolute paths.
2. Verify the fixed frame.
3. Verify every subscribed topic.
4. Verify every display type.
5. Close and reopen RViz2 with the saved file.
6. Rebuild the package.
7. Verify that the installed configuration can be loaded.

## File-storage rule

This directory is only for static `.rviz` configurations and documentation.

Do not store:

- Screenshots
- Videos
- Rosbags
- Occupancy maps
- RTAB-Map databases
- Point-cloud files
- Runtime logs
- Camera captures
- Temporary exported data

Those artifacts belong in their appropriate external project-data directories.

## Git policy

Approved `.rviz` configuration files and this README should be committed to Git.

Generated runtime data and large visualization captures should remain outside Git.