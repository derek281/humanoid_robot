# humanoid_slam Configuration Files

This directory contains ROS 2 parameter files used by the `humanoid_slam` package.

## Purpose

Configuration files in this directory will define parameters for:

- SLAM Toolbox 2D LiDAR mapping
- SLAM Toolbox localization
- RGB-D odometry
- RTAB-Map RGB-D SLAM
- Supporting SLAM monitoring nodes when required

Launch files will locate these files through the installed `humanoid_slam` package-share directory.

## Planned configuration files

The primary planned files are:

- `slam_toolbox_mapping.yaml`
- `slam_toolbox_localization.yaml`
- `rgbd_odometry.yaml`
- `rtabmap_rgbd.yaml`

The functional files will be created in their corresponding course sections.

## Naming rules

1. Use lowercase descriptive filenames.
2. Use underscores between words.
3. Use the `.yaml` extension.
4. Do not use generic names such as `config.yaml`, `test.yaml`, `new.yaml`, or `final.yaml`.
5. A filename must identify the algorithm and operating purpose.

## Canonical ROS 2 interfaces

Configuration files must preserve the official humanoid SLAM topics:

- `/lidar/scan`
- `/odom`
- `/imu/data`
- `/camera/color/image_raw`
- `/camera/depth/image_raw`
- `/camera/color/camera_info`
- `/map`
- `/map_metadata`

The canonical global frame chain is:

```text
map
└── odom
    └── base_link
```

The primary sensor frames are:

- `lidar_link`
- `imu_link`
- `camera_link`
- `camera_color_optical_frame`
- `camera_depth_optical_frame`

## Ownership rules

- Only one active system may publish `map → odom`.
- Only one active system may publish `odom → base_link`.
- Only one authoritative source may publish `/map`.
- SLAM Toolbox is the initial authoritative 2D mapper.
- RTAB-Map outputs remain namespaced during initial combined testing.

## Simulation-time rule

Configuration files may contain a `use_sim_time` parameter when required, but launch files must expose the operating-mode choice.

- Gazebo mode: `use_sim_time: true`
- Real-robot mode: `use_sim_time: false`

Do not make the complete package permanently dependent on simulation time.

## Portability rules

Configuration files must not contain:

- Windows drive paths
- WSL usernames
- `/home/<user>` paths
- `/root` paths
- `/mnt/c` or `/mnt/d` paths
- Docker-container-specific paths
- USB device names
- Camera serial numbers
- Passwords or credentials

Hardware-specific values belong in the appropriate bring-up or deployment configuration.

## YAML-format rules

- Use spaces, not tab characters.
- Preserve consistent indentation.
- Use valid ROS 2 parameter-file structure.
- Use explicit units in comments when a value could be ambiguous.
- Do not duplicate the same parameter with conflicting values.
- Do not copy an entire vendor configuration without reviewing every parameter.
- Validate every file before using it in a launch profile.

## Data-storage rule

This directory is for static configuration files only.

Do not store the following here:

- Occupancy maps
- RTAB-Map databases
- Rosbags
- Point clouds
- Runtime logs
- Camera calibration captures
- Generated test results
- Temporary parameter dumps
