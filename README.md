# Humanoid Robot

A practical ROS 2 Humble humanoid-robot platform for simulation, real hardware control, sensing, perception, SLAM, safety monitoring, shutdown coordination, and a browser-based engineering dashboard.

## Project status

Status reviewed on **2026-12-07** using the chapter IDs in the [course overview](docs/00.overview.md). The completed column describes work at its recorded scope, such as implementation, a software test, or simulation acceptance. Physical acceptance is listed where it remains pending.

A dash in the completed column means no completed work was verified for that chapter. A dash in the pending column means this review identified no open item for the recorded scope.

### Layer 00 — Development Foundation

| Chapter | Component | Completed or implemented | Pending |
| --- | --- | --- | --- |
| **00-01** | `humanoid_description` | Robot description, URDF, and meshes are in place. | — |
| **00-02** | `humanoid_common` | Shared YAML and contracts exist across packages. | Verify the standalone `humanoid_common` package scope. |
| **00-03** | Runtime startup | The dashboard and NanoPC MuJoCo entry points are documented under `runtime/`. Bash syntax checks passed. The MuJoCo position launch published 25 joint states and shut down cleanly in an isolated ROS test. | Verify the full startup and cleanup scripts on the target machines. |
| **00-04** | ROS bag recording | `runtime/rosbag.sh` records, inspects, and replays ROS bags. An isolated ROS test verified clean recording shutdown and replay of five joint-state samples. | — |
| **00-05** | `dataset_builder_node` | — | Rosbag-to-dataset builder. |
| **00-06** | `simulation_bridge_node` | MuJoCo model, interface, and restart checks passed. [Audit](ros2_ws/audit/layer_00_06/a01_evidence_matrix.md) · [Restart evidence](ros2_ws/audit/layer_00_06/c01_shutdown_restart_report.log) | Final C03 acceptance report. |
| **00-07** | Docker / Dev Container | Dockerfiles exist for the Dev PC, NanoPC, and Jetson. | Clean deployment verification. |

### Layer 01 — Physical Hardware

| Chapter | Component | Completed or implemented | Pending |
| --- | --- | --- | --- |
| **01-01** | ENCOS motors | ENCOS motors are documented and supported in software. | Physical actuator acceptance. |
| **01-02** | Main computer / Jetson / PC | Computer roles are documented. WinDevPC passed local ROS 2 messaging and the dashboard backend health check. [Acceptance checks](#chapter-01-02-computer-acceptance-checks) | Verify two-way ROS messaging across all three machines, the full dashboard runtime, and the NanoPC and Jetson peripherals. |
| **01-03** | RealSense D435i / D455 | Jetson camera acceptance procedure documented. All eight camera contract tests passed and the installed acceptance launch resolved. [Camera acceptance](#chapter-01-03-live-camera-acceptance) | Run live USB and RGB-D checks with the camera connected to the Jetson. |
| **01-04** | SLAMTEC LPX-T1M4 LiDAR | The course entry matches the configured LPX-T1M4. A virtual run received 20 scans and a healthy supervisor result. [LiDAR acceptance](#chapter-01-04-live-lidar-acceptance) | Confirm the physical model and verify live scans on the Jetson. |
| **01-05** | Pelvis IMU | The MicroStrain GX5-25 acceptance procedure is documented. A virtual run received 250 samples at 248.3 Hz with a healthy supervisor. [IMU acceptance](#chapter-01-05-live-imu-acceptance) | Verify the physical device, mounting orientation, and live IMU stream on the NanoPC. |
| **01-06** | ReSpeaker XVF3800 microphone array | The virtual hardware acceptance passed after five consecutive healthy supervisor reports. [Microphone acceptance](#chapter-01-06-live-microphone-acceptance) | Verify USB and ALSA detection, live audio, and direction of arrival on the Jetson. Live microphone-to-STT verification is also pending. |
| **01-07** | Speaker | Speaker output is represented in the system. | Physical speaker acceptance. |
| **01-08** | Wrist force/torque sensor | — | Verify wrist force/torque hardware. |
| **01-09** | Fingertip tactile sensors | — | Verify fingertip tactile hardware. |
| **01-10** | Foot pressure/load-cell sensors | — | Verify foot load-cell hardware. |
| **01-11** | Battery + BMS | Battery and BMS are documented. | Physical battery and BMS acceptance. |
| **01-12** | PDU / DC-DC / fuses | Power-panel support is represented in software. | Verify physical power distribution and protection. |
| **01-13** | E-stop switch | Physical E-stop is documented. | Verify physical E-stop behavior. |
| **01-14** | Proximity / bumper sensors | — | Verify proximity and bumper hardware. |

### Layer 02 — Hardware Drivers

| Chapter | Component | Completed or implemented | Pending |
| --- | --- | --- | --- |
| **02-01** | `encos_driver` | Eight protocol tests passed. The standalone launch is installed. The full-23 offline check kept the controller manager available and reported invalid feedback for all 23 actuators. [Driver](ros2_ws/src/encos_driver/README.md) | Verify live CAN feedback and qualify the physical motors. |
| **02-02** | Non-ENCOS actuator driver | Reference registry validated for 25 joints. The validator works from a relocated checkout and returns a failing exit code for invalid input. [Actuator inventory](#chapter-02-02-non-encos-actuator-inventory) | Identify a physical non-ENCOS actuator and verify its protocol before implementing its driver. |
| **02-03** | `realsense2_camera` and `humanoid_realsense` | The installed driver links against SDK 2.59.2. All eight camera contract tests passed. A synthetic ROS test verified that the supervisor reports healthy streams, detects stale aligned depth, and recovers when it returns. [Driver build and verification](ros2_ws/src/humanoid_realsense/README.md) | Qualify live camera streams and recovery on the Jetson. |
| **02-04** | `sllidar_ros2` and `humanoid_lidar` | Package rebuilt. The virtual launch accepts `fault_mode`. The supervisor accepted nominal scans and rejected four malformed scan cases. [Driver checks](#chapter-02-04-lidar-driver-checks) | Qualify physical UDP scans and reconnect behavior on the Jetson. |
| **02-05** | `imu_driver_node` | IMU driver integration exists. | Physical IMU input acceptance. |
| **02-06** | `mic_array_driver_node` | Microphone drivers build. | Live audio and sound-direction qualification. |
| **02-07** | `speaker_driver_node` | Speaker driver builds. | Physical playback verification. |
| **02-08** | `wrist_ft_driver_node` | — | Wrist force/torque driver coverage. |
| **02-09** | `fingertip_tactile_driver_node` | — | Fingertip tactile driver coverage. |
| **02-10** | `foot_pressure_driver_node` | — | Foot pressure driver coverage. |
| **02-11** | `bms_driver_node` | Virtual and I²C backends exist. Selected BMS tests passed in the combined run. | Physical battery and bus qualification. |
| **02-12** | `pdu_driver_node` | Power-panel package exists. | Verify PDU driver coverage and physical rail control. |
| **02-13** | `estop_driver_node` | Virtual E-stop driver exists. | Verify physical E-stop status reporting. |
| **02-14** | `proximity_bumper_node` | — | Proximity and bumper driver coverage. |

### Layer 03 — State Processing

| Chapter | Component | Completed or implemented | Pending |
| --- | --- | --- | --- |
| **03-01** | `humanoid_state_aggregator` | The package rebuilt and all 154 state-processing tests passed with localhost DDS. MuJoCo produced synchronized 25-joint state and healthy diagnostics. [State aggregation checks](#chapter-03-01-state-aggregation-checks) | Verify synchronization and diagnostics with the physical joint and IMU publishers. |
| **03-02** | `robot_state_publisher` | A fresh fixed-base MuJoCo audit passed all **21 checks** with 25 articulated transforms and 200 matching state timestamps. [TF verification](#chapter-03-02-articulated-tf-verification) · [Prior acceptance](ros2_ws/src/humanoid_state_processing/evidence/layer_03_02/LAYER_03_02_TF_ACCEPTED) | Rerun floating-base TF acceptance with a pose inside the validated limits. |
| **03-03** | `humanoid_floating_base_estimator` | Fixed-base MuJoCo produced 42 complete double-support estimates, odometry, and both root transforms. [Estimator verification](#chapter-03-03-floating-base-estimator-verification) | Verify the estimator with physical joint, IMU, and contact data, and qualify floating-base motion. |
| **03-04** | `contact_state_builder_node` | All 12 core tests passed. The deterministic harness verified canonical state at 20 Hz, and the fixed-base MuJoCo audit passed with 160 valid double-support outputs. [Contact verification](#chapter-03-04-contact-estimation-verification) | Qualify floating-base support transitions and physical contact estimation. [Prior closure report](ros2_ws/src/humanoid_contact_estimation/docs/03-04.29_COMPLETE_CLOSURE/03-04.29_FINAL_SUMMARY.json) |
| **03-05** | `power_monitor_node` | The clock-reset regression and localhost ROS checks passed. The monitor classified normal, warning, critical, BMS fault, invalid, and stale telemetry, then recovered on valid input. [Power monitor verification](#chapter-03-05-power-monitor-verification) | Verify readings and health thresholds against the physical BMS. |
| **03-06** | `fall_detection_node` | Fall detection and deterministic test tooling exist. | Physical-system acceptance. |
| **03-07** | `hardware_diagnostic_node` | Several subsystems publish diagnostics. | Unified hardware diagnostics acceptance. |

### Layer 04 — Safety

| Chapter | Component | Completed or implemented | Pending |
| --- | --- | --- | --- |
| **04-01** | `safety_gate_node` | The trajectory gate was exercised in qualified simulated motion. [Qualification record](docs/qualification/layer_09_07_07_10_06_software_closure.md) | Physical-system acceptance. |
| **04-02** | `joint_limit_checker_node` | Joint-limit checking was exercised in the simulated motion path. | Physical-system acceptance. |
| **04-03** | `force_limit_checker_node` | Joint-effort checking exists. | Verify wrist force/torque limit enforcement. |
| **04-04** | `thermal_safety_node` | Thermal monitoring is implemented. | Verify physical thermal behavior. |
| **04-05** | `emergency_stop_manager_node` | E-stop supervision is implemented. | Verify physical E-stop behavior and power removal. |

### Layer 05 — Low-Level Control

| Chapter | Component | Completed or implemented | Pending |
| --- | --- | --- | --- |
| **05-01** | `controller_manager` | MuJoCo activated all three controllers. The trajectory controller claimed exactly 23 position interfaces, and the ROS graph cleared after shutdown. [Controller verification](#chapter-05-01-controller-manager-verification) | Verify controller and interface ownership on the physical NanoPC. |
| **05-02** | `joint_state_broadcaster` | MuJoCo verified one publisher per joint-state topic, 25 joints with 75 state interfaces, and two state-only wrists. [Joint-state verification](#chapter-05-02-joint-state-broadcaster-verification) | Whole-robot hardware acceptance. |
| **05-03** | `joint_trajectory_controller` | MuJoCo rejected a partial goal and completed a 23-joint position goal through the public action. The measured elbow return error was under 0.001 rad. [Trajectory verification](#chapter-05-03-joint-trajectory-controller-verification) | Physical ENCOS motion acceptance. |
| **05-04** | `hand_controller_node` | Candidate trajectory preview for six planned finger joints per hand. [Hand controller](#chapter-05-04-hand-controller) | Articulated simulation model, grasp presets, actuator qualification, and hardware execution. |
| **05-05** | Whole-Body Position Control (WBPC) | `wbpc_ros2_node` generates bounded position references for 23 joints. [WBPC verification](#chapter-05-05-whole-body-position-control) | Closed-loop WBPC position execution and physical ENCOS qualification. |
| **05-06** | `balance_controller_node` | MuJoCo verified LIPM/DCM corrections from fused COM, invalid status on stale input, and WBPC reference recovery. [Standing balance verification](#chapter-05-06-standing-balance-controller) | Closed-loop standing balance and physical disturbance rejection. |
| **05-07** | `walking_controller_node` | Sustained forward walking qualified over 20 m in standalone MuJoCo. One step pair also qualified through the public ROS trajectory safety gate. [Walking validation](#chapter-05-07-walking-controller) | Qualify sustained walking through ROS, lateral and backward gaits, WBPC swing execution, and physical walking. |

### Layer 06 — Perception / Navigation / Manipulation

| Chapter | Component | Completed or implemented | Pending |
| --- | --- | --- | --- |
| **06-01** | `object_detection_node` | Installed YOLO detector verified offline through the ROS launch with best-effort image delivery, bounded boxes, debug image, and an empty result for a blank frame. | Live RealSense acceptance. |
| **06-02** | `yolo_segmentation_node` | ROS sample and blank-frame checks passed. Offline segmentation weights are packaged from the project-wide `offline_pkg/`. [Segmentation node](ros2_ws/src/humanoid_perception/humanoid_perception/yolo_segmentation_node.py) | **06-02.17–20** Live RealSense and Jetson acceptance. |
| **06-03** | `depth_pose_estimation_node` | Depth-based 3D object positions verified with calibrated ROS test frames. | Live RealSense position accuracy. |
| **06-04** | `table_plane_detection_node` | Floor and table-height plane detection verified on calibrated ROS point clouds with noise, outliers, and a wall. | Live RealSense plane accuracy. |
| **06-05** | `object_relation_node` | Object-to-object and object-to-plane relationships verified through the depth and plane nodes with calibrated ROS fixtures. | Live RealSense scene acceptance. |
| **06-06** | `human_detection_node` | Person bounding-box tracking verified offline on YOLO detections and tracking lifecycle fixtures. Face detection, tracking, and recognition are available separately. | Live RealSense tracking acceptance. |
| **06-07** | `scene_state_builder_node` | Timestamped semantic scene assembly verified through the depth, tracking, plane, and relationship nodes. | Live RealSense scene acceptance. |
| **06-08** | SLAM Toolbox / RTAB-Map | LiDAR and RGB-D occupancy mapping, map transforms, and map persistence verified in headless Gazebo. | Physical LiDAR and RealSense mapping acceptance. |
| **06-09** | Nav2 AMCL | Standalone localization verified with a synthetic reference and a saved map in Gazebo. [Localization guide](#chapter-06-09-standalone-localization) | Physical localization acceptance. |
| **06-10** | Nav2 global planner | [Path planning](#chapter-06-10-global-path-planning) verified with AMCL in Gazebo and LiDAR obstacle rerouting in a controlled ROS test. | Qualify the footprint and map on the physical robot. |
| **06-11** | MoveIt `move_group` | [Arm planning](#chapter-06-11-moveit-arm-planning) verified from live headless MuJoCo joint states and with a standalone demo. | Qualify the physical planning scene and trajectory execution. |

#### Chapter 06-01 Object detection

The installed perception package includes the YOLO detection weights. The detector accepts the RealSense best-effort color stream. It publishes class labels, confidence scores, and pixel bounding boxes on `/perception/objects`, and an annotated image on `/perception/debug_image`.

The isolated ROS check used a recorded image and a blank frame. The detector found one bus and two people in the recorded image and returned an empty detection list for the blank frame. The JSON and annotated image matched the source image dimensions, frame ID, and timestamp.

For live acceptance, start the [RealSense stream](#chapter-01-03-live-camera-acceptance). Build `humanoid_perception`, source the workspace on the camera's ROS domain, and run:

```bash
ros2 launch humanoid_perception object_detection.launch.py
```

With a known object in view, check `/perception/objects` and verify its box on `/perception/debug_image`. Remove the object from the scene and check that it disappears from the detections. Record the camera and the result before closing live acceptance.

#### Chapter 06-02.17 Live RealSense segmentation

The installed perception package includes [the project-wide segmentation weights](offline_pkg/perception/models/yolov8n-seg.pt). The original package-relative weights path links to the same file. The node accepts the RealSense best-effort color stream and publishes masks at the input resolution.

An isolated ROS test published the repository's bus sample using best-effort image delivery. It produced four detections and a binary 810 × 1080 mask with 364,174 foreground pixels. A blank frame produced zero detections and an empty mask. In both cases the mask and debug images retained the input header.

On the camera host, bring up the [RealSense stream](#chapter-01-03-live-camera-acceptance), build `humanoid_perception`, and source the workspace in a separate terminal on the camera's ROS domain:

```bash
ros2 run humanoid_perception yolo_segmentation_node --ros-args \
  -p image_topic:=/camera/color/image_raw
```

Place an object in the camera view and check that `/perception/segmentation/result_json` reports detections and that `/perception/segmentation/debug_image` shows masks aligned to the live image. Repeat on the Jetson with the full project checkout so the offline weights are available at build time. Record the device, output rate, and observed mask alignment. Live-camera and Jetson acceptance remain open.

#### Chapter 06-03 Depth-based object positions

The node matches Chapter 06-01 detections with aligned depth by acquisition timestamp. It uses the median valid depth in the center of each box and the color camera intrinsics to estimate a visible-surface position in meters. The output is expressed in the camera optical frame, with x right, y down, and z forward. Bounding boxes and depth alone leave object orientation undetermined.

The offline ROS test recovered the calibrated target position `(0.04, 0.02, 2.00)` m and checked delayed detections, both depth encodings, missing depth, mismatched frames, and stale timestamps. The installed YOLO node also produced three detections on the bus image, each of which yielded a position at the supplied synthetic depth of 2.50 m.

After starting the RealSense color and aligned-depth streams and the Chapter 06-01 detector, run the following in the same ROS domain:

```bash
ros2 run humanoid_perception depth_pose_estimation_node
```

Inspect `/perception/objects_3d`. Each position retains the source detection and timestamps. Missing object depth gives a null position with a reason. A mismatched frame, image size, or timestamp produces an error without any positions. For live acceptance, place a known target at measured positions and compare the reported coordinates with those measurements.

#### Chapter 06-04 Table and floor planes

The detector reads `/camera/depth/points` and transforms clouds at their acquisition timestamps into a level frame whose origin is on the floor. It fits near-horizontal planes in separate floor and table height bands and publishes the centers, normals, and fit statistics on `/perception/support_planes`. The table label identifies a table-height surface candidate. The reported span describes the observed inliers.

In the offline ROS test, a noisy cloud with a wall and outliers produced a floor at 0.00009 m and a table-height plane at 0.75015 m. The table's test height was 0.750 m. A wall-only scene returned no planes. Missing or stale transforms returned errors without plane estimates.

For live acceptance, enable the [RealSense point cloud](ros2_ws/src/humanoid_realsense/README.md) and verify the calibrated TF from the camera to your level ground frame. Run these commands on the camera's ROS domain after building and sourcing `humanoid_perception`:

```bash
ros2 run humanoid_perception table_plane_detection_node
ros2 topic echo --once --full-length /perception/support_planes std_msgs/msg/String
```

The default ground frame is `base_footprint`. Set `ground_frame` to the calibrated level frame if your setup uses another name. Compare the reported floor and table heights with measured heights on the robot.

#### Chapter 06-05 Object relationships

The node transforms the positions from `/perception/objects_3d` into `base_footprint` at the aligned-depth timestamp. It publishes directional and proximity relationships on `/perception/object_relations`. Each pair uses the original detection indices within that frame. The default axis deadband is 0.05 m and the proximity threshold is 0.35 m.

When a compatible support-plane estimate is at most 0.75 s old, the node reports signed distances to the floor and table-height planes. `near_plane` describes geometric proximity within 0.05 m. Establishing physical support requires additional evidence about the object and the surface footprint.

The offline ROS test ran the Chapter 06-03 and 06-04 nodes with calibrated synthetic inputs. It verified that two objects 0.149 m apart were reported as near, with the first in front of and to the left of the second. A third object 5 mm from the table plane was reported as near that plane. The test also verified that stale planes are omitted and a missing transform produces an error without relationships.

With the depth and plane nodes running in the same ROS domain, start the relationship node and inspect its output in a separate terminal:

```bash
ros2 run humanoid_perception object_relation_node
ros2 topic echo --once --full-length /perception/object_relations std_msgs/msg/String
```

For live acceptance, place two known objects at measured positions, exchange their left–right positions, and verify that the corresponding predicate changes. Then place one object close to the observed table plane and compare its reported signed distance.

#### Chapter 06-06 Person detection and tracking

The node tracks `person` boxes from the Chapter 06-01 detector and publishes anonymous, stream-local IDs on `/perception/people`. Boxes are in source image pixels. A second matching observation confirms a new track. Missing observations are reported as lost, and tracks expire after the configured number of missed frames. The node also clears tracks after a long input gap or a change in the image frame or resolution. IDs describe visible tracks within one process run.

The offline ROS test kept the initial two person IDs across three translated frames processed by the installed YOLO detector. Controlled inputs also verified detection reordering, short dropout recovery, track expiration, and reset after an input gap. The existing face-tracker suite passed all 21 tests.

With the detector running in the camera's ROS domain, start and inspect the tracker:

```bash
ros2 run humanoid_perception human_detection_node
ros2 topic echo --once --full-length /perception/people std_msgs/msg/String
```

For live acceptance, record two people moving separately through the image. Verify stable IDs while they remain visible, recovery after a short interruption, and expiration when they leave the frame. Live crossings and longer occlusions still require camera testing.

#### Chapter 06-07 Semantic scene state

The builder publishes `/perception/scene_state` as JSON. It joins 2D detections, tracked people, depth positions, and spatial relationships by camera frame and acquisition timestamp. The original detection index links each object to its position, track ID, and relationships. Object positions use the camera optical frame. Spatial relationships and support planes identify their reference frames separately.

The builder waits up to 0.5 s by default for matching inputs, then publishes what it has. The `inputs` field reports each companion as `ready`, `missing`, or `error`. Unavailable positions and track IDs are null. The builder can include a support-plane estimate from the configured ground frame up to 0.75 s before the aligned-depth timestamp, or the camera timestamp when depth is unavailable. If the relationship result used a support plane, the builder selects that same plane stamp.

With the detector and the Chapter 06-03 through 06-06 nodes running in the same ROS domain, start the builder and inspect its output from a second terminal:

```bash
ros2 run humanoid_perception scene_state_builder_node
ros2 topic echo --once --full-length /perception/scene_state std_msgs/msg/String
```

The offline ROS test assembled four detections, two person tracks, three object pairs, and six object-to-plane relationships from calibrated fixtures. It also verified that a partial scene omits stale geometry. For live acceptance, move a known object and walk through the camera view. Check that the object position, relationships, and visible track update together.

#### Chapter 06-08 LiDAR and RGB-D SLAM

SLAM Toolbox builds a 2D occupancy grid from `/lidar/scan` and publishes `/map`. RTAB-Map builds a 2D occupancy grid from synchronized color, aligned depth, and camera intrinsics and publishes `/rtabmap/map`. Both use stamped odometry transforms and publish `map → odom`. Run one mapper at a time on the robot's TF tree.

Build and source the packages from `ros2_ws`:

```bash
source /opt/ros/humble/setup.bash
PYTHONNOUSERSITE=1 colcon build --symlink-install --packages-select humanoid_gazebo humanoid_slam
source install/setup.bash
```

Run either Gazebo launch and drive the simulated mobile base to update the map. Omit `gui:=false` to see the robot and room in Gazebo. Use `map` as the fixed frame in RViz and add the occupancy-grid topic for the chosen mapper.

```bash
ros2 launch humanoid_slam gazebo_lidar_slam.launch.py gui:=false
```

```bash
mapping_dir=$(mktemp -d)
ros2 launch humanoid_slam gazebo_rgbd_slam.launch.py gui:=false database_path:="$mapping_dir/map.db"
```

The headless checks moved the mobile base about 0.8 m with each mapper. Both 5 cm grids contained free and occupied cells, updated during motion, and had a valid transform from `map` to the sensor. SLAM Toolbox serialized its pose graph. RTAB-Map saved its grid and reloaded it from the database after restart. A synthetic RealSense-style test produced grids from best-effort camera messages 15 ms apart and rejected pairs 85 ms apart with the default 40 ms limit.

Use the same RGB-D database path to reopen a map, or a new path to start fresh. Inspect the current grid with `ros2 topic echo --once /map --field info` for SLAM Toolbox or `ros2 topic echo --once /rtabmap/map --field info` for RTAB-Map.

For live mapping, start the [LiDAR](#chapter-01-04-live-lidar-acceptance) or [RealSense](#chapter-01-03-live-camera-acceptance) and verify odometry and the calibrated sensor transform in the same ROS domain. Start the standalone launch for the sensor in use:

```bash
ros2 launch humanoid_slam lidar_slam.launch.py use_sim_time:=false
```

```bash
ros2 launch humanoid_slam rtabmap_rgbd_mapping.launch.py use_sim_time:=false \
  depth_topic:=/camera/aligned_depth_to_color/image_raw approx_sync:=true
```

For physical acceptance, map a loop in a measured room, verify that the walls line up when returning to the starting point, and save the resulting map. Record the sensor, odometry source, and map file.

#### Chapter 06-09 Standalone localization

Nav2 AMCL estimates the robot's planar pose on a saved occupancy map. The map server publishes `/map`. AMCL uses `/lidar/scan` and the `odom → base_footprint` transform to publish `/amcl_pose` with covariance and the `map → odom` transform. The launch configures and activates both nodes. Stop any R06-08 mapper on the same TF tree before starting localization.

Build and source `humanoid_slam` using the R06-08 workspace setup. For a Gazebo test, start the mobile base in one terminal and run localization in a second terminal on the same ROS domain:

```bash
ros2 launch humanoid_gazebo humanoid_mobile_base_world.launch.py gui:=false
```

```bash
map_path="$(ros2 pkg prefix --share humanoid_slam)/maps/humanoid_slam_room_v02.yaml"
ros2 launch humanoid_slam localization.launch.py map:="$map_path" use_sim_time:=true
```

Start RViz on the simulation clock with `rviz2 --ros-args -p use_sim_time:=true`. Set its fixed frame to `map`, display `/map`, and use **2D Pose Estimate** to mark the robot's approximate starting position and heading. Drive the simulated base and check the pose and TF:

```bash
ros2 topic echo --once /amcl_pose
ros2 run tf2_ros tf2_echo map base_footprint
```

The Gazebo test loaded the saved 5 cm map and verified activation of both Nav2 nodes on the simulation clock. After 0.90 m of simulated mobile-base travel, the final estimate differed from the Gazebo reference by 0.050 m and 0.005 rad in the retest with the corrected map thresholds. A separate ROS fixture tested diagonal motion and rotation with an offset odometry frame. It confirmed that AMCL waited for initialization and that the last five estimates stayed within 0.10 m and 0.04 rad of the reference trajectory.

On the physical robot, use the map saved for that room and `use_sim_time:=false`. With calibrated LiDAR and odometry running, initialize at a marked pose. Compare the reported position and heading at several marked locations and after returning to the start.

#### Chapter 06-10 Global path planning

The Nav2 planner computes an A* route in `map` through the `/compute_path_to_pose` action. Its global costmap combines `/map`, obstacles observed on `/lidar/scan`, and clearance around obstacles. The planner uses the current `map → base_footprint` pose by default and returns a `nav_msgs/Path`. The saved room maps preserve unobserved cells as unknown so the planner can avoid those areas.

Build and source `humanoid_slam` using the R06-08 workspace setup. Start Gazebo and initialize localization as in [R06-09](#chapter-06-09-standalone-localization). Once the robot pose is available, start the planner on the same ROS domain:

```bash
ros2 launch humanoid_slam navigation_planner.launch.py use_sim_time:=true
```

Wait for `/planner_server` to become active and for `/global_costmap/costmap` to show the map in RViz. Add a Path display for `/plan`, then request a route from the current pose to `(2.0, 1.0)` in the saved Gazebo room:

```bash
ros2 action send_goal /compute_path_to_pose nav2_msgs/action/ComputePathToPose \
  '{goal: {header: {frame_id: map}, pose: {position: {x: 2.0, y: 1.0}, orientation: {w: 1.0}}}, planner_id: GridBased, use_start: false}'
```

In the headless Gazebo run, the planner returned a 2.21 m route with 87 poses, starting at the AMCL pose. In a controlled ROS test, a LiDAR obstacle changed a 6.00 m route to a 10.48 m detour. The shorter route returned after LiDAR cleared the obstruction. Goals in occupied, unknown, disconnected, and out-of-map areas returned no path.

The default 0.30 m footprint radius is for the simulated mobile base. On the physical robot, use `use_sim_time:=false`, set the measured footprint in the planner parameters, and verify route clearance on the robot's saved map.

#### Chapter 06-11 MoveIt arm planning

The `humanoid_moveit_config` package loads the canonical ASIMOV URDF and plans with OMPL RRTConnect. Each of `left_arm` and `right_arm` plans the three shoulder joints and elbow. KDL supports position goals at the wrist center. The wrist-yaw joints remain in the measured robot state. Planning uses the pelvis frame and checks collisions with the modeled robot geometry and objects supplied to the planning scene. Trajectory execution is disabled in this launch.

From `ros2_ws`, build the package and start the standalone demo with a stationary joint-state publisher:

```bash
source /opt/ros/humble/setup.bash
colcon build --symlink-install --packages-select humanoid_moveit_config
source install/setup.bash
ros2 launch humanoid_moveit_config move_group.launch.py demo_joint_states:=true
```

From a second terminal on the same ROS domain, request a left-arm plan. A successful response has `error_code.val: 1`, four arm joint names, and timed trajectory points.

```bash
ros2 service call /plan_kinematic_path moveit_msgs/srv/GetMotionPlan '
motion_plan_request:
  group_name: left_arm
  planner_id: RRTConnect
  start_state: {is_diff: true}
  num_planning_attempts: 1
  allowed_planning_time: 2.0
  max_velocity_scaling_factor: 0.5
  max_acceleration_scaling_factor: 0.5
  goal_constraints:
    - joint_constraints:
        - {joint_name: left_shoulder_pitch_joint, position: -0.24, tolerance_above: 0.002, tolerance_below: 0.002, weight: 1.0}
        - {joint_name: left_shoulder_roll_joint, position: -0.35, tolerance_above: 0.002, tolerance_below: 0.002, weight: 1.0}
        - {joint_name: left_shoulder_yaw_joint, position: 0.0, tolerance_above: 0.002, tolerance_below: 0.002, weight: 1.0}
        - {joint_name: left_elbow_joint, position: 0.55, tolerance_above: 0.002, tolerance_below: 0.002, weight: 1.0}
'
```

To plan from the measured MuJoCo state, stop the demo and start the canonical simulator and the MuJoCo planning launch in separate terminals. The adapter converts the simulator's joint positions to the URDF reference while preserving joint-state timestamps.

```bash
ros2 launch humanoid_mujoco asimov_mujoco_position_runtime.launch.py headless:=true
```

```bash
ros2 launch humanoid_moveit_config mujoco_planning.launch.py
```

The live headless MuJoCo test planned both arms from the measured 25-joint state. The wrist-position plan finished 7 mm from its target, and the planner rejected collision-blocked and unreachable goals. The standalone demo passed the same checks. On this host, the installed MoveIt 2.5.9 process can crash during shutdown after planning. [MoveIt shutdown issue](https://github.com/moveit/moveit2/issues/1597)

### Layer 07 — Skill Manager / Skills

| Chapter | Component | Completed or implemented | Pending |
| --- | --- | --- | --- |
| **07-01** | `available_skills_node` | — | General skill registry. |
| **07-02** | `skill_manager_node` | Saved-action execution is implemented and has a successful simulation run. [Motion library](ros2_ws/src/humanoid_motion_library/README.md) | General skill manager. |
| **07-03** | `look_at_object_skill_node` | — | Reusable look-at-object skill. |
| **07-04** | `reach_to_pose_skill_node` | — | Reusable reach-to-pose skill. |
| **07-05** | `grasp_object_skill_node` | — | Reusable grasp skill. |
| **07-06** | `verify_grasp_skill_node` | — | Grasp verification skill. |
| **07-07** | `handover_skill_node` | — | Reusable handover skill. |
| **07-08** | `walk_to_skill_node` | — | Reusable walk-to skill. |
| **07-09** | `stop_motion_skill_node` | Saved-action stop/cancel operations exist. | Current end-to-end physical stop/cancel acceptance. |

### Layer 08 — AI / Voice / VLA / Human Interaction

| Chapter | Component | Completed or implemented | Pending |
| --- | --- | --- | --- |
| **08-01** | `speech_to_text_node` | [Offline Whisper transcription](#chapter-08-01-speech-to-text) verified through the ROS source selector with English and Korean recordings. | Live microphone acceptance. |
| **08-02** | `voice_command_node` | [English and Korean voice-command parsing](#chapter-08-02-voice-command-parsing) verified through ROS. | Live microphone acceptance. |
| **08-03** | `scene_prompt_builder_node` | [Scene-to-prompt conversion](#chapter-08-03-scene-prompt-builder) verified through the R06-07 ROS pipeline with RGB-D fixtures. | Live RealSense scene acceptance. |
| **08-04** | `llm_bridge_node` | [Local LLM bridge](#chapter-08-04-llm-bridge) verified through ROS with text and R08-03 scene context. | Robot deployment. |
| **08-05** | `vla_node` | [Vision-grounded object skill proposals](#chapter-08-05-vision-language-action) verified through ROS with a local Qwen2.5-VL model. | Live camera acceptance on the robot. |
| **08-06** | `skill_command_decoder_node` | [Typed skill command decoding](#chapter-08-06-skill-command-decoder) for voice, vision, and structured LLM outputs. | Layer 07 executor integration. |
| **08-07** | `task_memory_node` | [Persistent task memory](#chapter-08-07-task-memory) with ROS lifecycle updates, restart recovery, and confirmation records. | Layer 07 execution reporting. |
| **08-08** | `human_confirmation_node` | [Operator review](#chapter-08-08-human-confirmation) verified through ROS approval, rejection, expiration, and restart. | Layer 07 executor integration. |
| **08-09** | Dashboard AI Tasks | [Browser operator review](#chapter-08-09-dashboard-ai-tasks) and task history verified through ROS and the production dashboard. | Robot deployment. |

#### Chapter 08-01 Speech to text

`humanoid_stt` uses the local multilingual Whisper small model. The audio source selector supplies 16 kHz mono PCM16 in 20 ms `AudioFrame` messages on `/stt/audio/input`. The node publishes plain text on `/stt/transcript` and structured final results on `/stt/final`. The final JSON includes the source, language, utterance timestamps, and duplicate flag. The default language is Korean (`ko`). A language change applies when the next utterance starts.

From the repository root, build the vendored Whisper libraries for the current computer. If `offline_pkg/stt/models/ggml-small.bin` is absent, fetch it with `hf download ggerganov/whisper.cpp ggml-small.bin --local-dir offline_pkg/stt/models`. [Whisper model file](https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-small.bin)

```bash
cmake -S offline_pkg/stt/whisper.cpp-1.9.4 -B offline_pkg/stt/whisper.cpp-1.9.4/build \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=ON \
  -DWHISPER_BUILD_EXAMPLES=OFF -DWHISPER_BUILD_TESTS=OFF
cmake --build offline_pkg/stt/whisper.cpp-1.9.4/build --target whisper --parallel 2

cd ros2_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install --packages-up-to humanoid_stt humanoid_microphone
source install/setup.bash
```

Start the selector and recognizer in separate terminals with the same workspace and ROS domain:

```bash
ros2 launch humanoid_microphone audio_source_selector.launch.py
```

```bash
ros2 launch humanoid_stt stt.launch.py
```

For an offline check, run these commands from the repository root in another sourced terminal. To try a Korean recording, set `language` to `ko` and pass its WAV path to `replay_wav`.

```bash
ros2 param set /audio_source_selector selected_source pc
ros2 param set /stt_node language en
timeout 30s ros2 topic echo --once --full-length /stt/final std_msgs/msg/String &
stt_echo_pid=$!
ros2 run humanoid_stt replay_wav offline_pkg/stt/whisper.cpp-1.9.4/samples/jfk.wav
wait "$stt_echo_pid"
```

The offline ROS check matched the English reference and verified that a language switch during speech takes effect on the following utterance. It also checked short-burst rejection, duplicate suppression within one source, and input-timeout recovery. One Korean FLEURS recording, with its audio level raised for the configured voice-activity thresholds, produced 18.2% character error after removing spaces and punctuation. [FLEURS dataset](https://huggingface.co/datasets/google/fleurs)

For live acceptance, start the [ReSpeaker pipeline](#chapter-01-06-live-microphone-acceptance) and select `xvf3800` on the source selector. Check `/stt/status` and confirm that `/stt/final` records the expected text and microphone source when you speak in the configured language.

#### Chapter 08-02 Voice command parsing

`humanoid_voice_command` reads the R08-01 schema-2 transcripts on `/stt/final`. A supported phrase publishes a schema-1 JSON candidate on `/voice/intent` with the intent, arguments, original transcript, language, utterance ID, source frame ID, and start and end timestamps. `/voice/status` reports whether each transcript was parsed or ignored, with a reason such as `duplicate` or `unsupported_phrase`. All three topics use `std_msgs/msg/String`.

| English example | Korean example | Intent | Argument |
| --- | --- | --- | --- |
| Stop moving. | 정지하세요. | `stop_motion` | — |
| Look at the red cup. | 빨간 컵을 봐 주세요. | `look_at_object` | `object` |
| Pick up the cup. | 컵을 집어 주세요. | `grasp_object` | `object` |
| Hand me the cup. | 컵을 건네줘. | `handover` | `object` |
| Go to the kitchen. | 주방으로 가세요. | `walk_to` | `destination` |

Build and start the parser from `ros2_ws`.

```bash
source /opt/ros/humble/setup.bash
colcon build --symlink-install --packages-select humanoid_voice_command
source install/setup.bash
ros2 run humanoid_voice_command voice_command_node
```

In another terminal on the same ROS domain with the workspace sourced, run `ros2 topic echo --full-length /voice/intent std_msgs/msg/String`. Replay a command through the R08-01 pipeline or publish a sample transcript directly from a third terminal.

```bash
ros2 topic pub --once /stt/final std_msgs/msg/String \
  "data: '{\"schema\":2,\"result_type\":\"final\",\"is_final\":true,\"duplicate\":false,\"utterance_id\":1,\"language\":\"en\",\"source_frame_id\":\"fixture\",\"start_stamp_ns\":1000000000,\"end_stamp_ns\":2000000000,\"text\":\"Look at the red cup.\"}'"
```

The sample should produce `look_at_object` with `{"object":"red cup"}`. Use a fresh utterance ID when repeating the command. R08-06 decodes skill candidates, and R08-08 handles human confirmation.

An offline ROS run verified English and Korean transcript inputs, replayed two synthesized English commands through Whisper, and confirmed that a Korean narration recording produced no intent.

#### Chapter 08-03 Scene prompt builder

`scene_prompt_builder_node` converts each R06-07 snapshot from `/perception/scene_state` into a schema-1 JSON prompt on `/ai/scene_prompt`. Both topics use `std_msgs/msg/String`. The output includes the camera frame and acquisition stamp, a system message describing how to interpret the scene, and a user message containing the compact JSON snapshot. R08-04 can use the `messages` array as context for model requests.

The snapshot retains object labels and detection indices, available depth positions, person track IDs, and spatial relationships. Camera coordinates, pair relationships, and support planes retain their respective frame IDs. Companion inputs report `ready`, `missing`, or `error`. Unavailable positions and tracks are null. The prompt keeps up to 24 detections and 48 entries in each relationship list. `truncated` indicates when these limits apply.

Build and start the node from `ros2_ws`.

```bash
source /opt/ros/humble/setup.bash
colcon build --symlink-install --packages-select humanoid_scene_prompt
source install/setup.bash
ros2 run humanoid_scene_prompt scene_prompt_builder_node
```

In another sourced terminal on the same ROS domain, run `ros2 topic echo --full-length /ai/scene_prompt std_msgs/msg/String`. Start the R06-07 scene pipeline or publish this sample from a third terminal.

```bash
ros2 topic pub --once /perception/scene_state std_msgs/msg/String \
  "data: '{\"schema_version\":1,\"stamp\":{\"sec\":1,\"nanosec\":0},\"frame_id\":\"camera_color_optical_frame\",\"inputs\":{},\"objects\":[{\"detection_index\":0,\"class_name\":\"cup\",\"confidence\":0.9}]}'"
```

The example produces a prompt containing detection 0 and marks all companion inputs as missing.

The offline ROS test ran R06-07 through R08-03 with calibrated RGB-D fixtures. It preserved four detections, two person tracks, three object pairs, and six plane relationships, and verified that incomplete scenes and upstream errors stayed visible in the prompt.

#### Chapter 08-04 LLM bridge

`llm_bridge_node` sends explicit ROS requests to a local chat model on `127.0.0.1:8080/v1/chat/completions` by default. It caches the latest valid R08-03 prompt on `/ai/scene_prompt`. A schema-1 message on `/ai/llm/request` supplies a unique `request_id`, question `text`, and optional `use_scene` flag. With `use_scene:true`, the cache must have received a scene in the last two seconds by default. Requests without the flag use text alone. All three ROS topics involved in requests, responses, and scene context use `std_msgs/msg/String`.

The node publishes a schema-1 reply on `/ai/llm/response` with the request ID, model name, and scene frame and timestamp when used. A successful reply includes `text` and `finish_reason`. A reply with `finish_reason:"length"` reached the token limit. The bridge returns explicit error codes for rejected requests, missing or expired scene context, and backend failures. It accepts one model request at a time and replies `busy` to new requests while that call is running. Retry with a new request ID. For structured skill responses, set `"mode":"skill_command"` as described in [R08-06](#chapter-08-06-skill-command-decoder).

Run a local server with a chat model. This example uses Qwen with `llama-server` available on `PATH`. [llama.cpp server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md#post-v1chatcompletions-openai-compatible-chat-completions-api) · [Qwen model](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF)

```bash
hf download Qwen/Qwen2.5-0.5B-Instruct-GGUF qwen2.5-0.5b-instruct-q4_k_m.gguf \
  --local-dir /tmp/asimov-llm
llama-server -m /tmp/asimov-llm/qwen2.5-0.5b-instruct-q4_k_m.gguf \
  --host 127.0.0.1 --port 8080 --alias local-model -c 8192 -np 1
```

Build and start the bridge from `ros2_ws`.

```bash
source /opt/ros/humble/setup.bash
colcon build --symlink-install --packages-up-to humanoid_llm_bridge
source install/setup.bash
ros2 run humanoid_llm_bridge llm_bridge_node
```

In another sourced terminal on the same ROS domain, run `ros2 topic echo --full-length /ai/llm/response std_msgs/msg/String`. Send this request from a third terminal.

```bash
ros2 topic pub --once /ai/llm/request std_msgs/msg/String \
  "data: '{\"schema\":1,\"request_id\":\"ask-001\",\"text\":\"Reply with the single word READY.\"}'"
```

For a scene question, start the R08-03 pipeline, use a new request ID, and add `"use_scene":true`. Startup parameters `server_port`, `model`, `max_tokens`, `timeout_sec`, and `scene_max_age_sec` configure the local endpoint, output limit, HTTP idle timeout, and cache age.

The local CPU test with Qwen 2.5 returned `READY` for the standalone request and `cup` for a question about an R06-07 fixture processed by R08-03. A separate ROS run verified scene expiration, one-request admission, duplicate suppression, backend failure reporting, and recovery after timeout.

#### Chapter 08-05 Vision-language-action

`vla_node` grounds `look_at_object`, `grasp_object`, and `handover` requests in camera images. It accepts object intents from R08-02 on `/voice/intent` and explicit requests on `/ai/vla/request`. It matches RGB or BGR images from `/camera/color/image_raw` with R06-07 detections on `/perception/scene_state` by frame ID, acquisition timestamp, and image size. A frame must have been received in the last 1.5 seconds by default.

The local vision model checks each relevant detection crop against the requested object. The node proposes a skill only when one candidate matches and the model rules out the alternatives. A request with more than four relevant candidates, unavailable inputs, an ambiguous target, or a backend failure yields a rejection reason. Each schema-1 result on `/ai/vla/proposal` includes the request ID. A proposal also includes the intent, original object argument, matched detection index and class, camera frame, and acquisition timestamp. The topics carrying requests and results use `std_msgs/msg/String`. R08-06 handles skill decoding and R08-08 handles human confirmation.

Start a local vision-capable `llama-server` on port 8081. This configuration uses a quantized Qwen2.5-VL model with its vision projector. [Qwen2.5-VL model files](https://huggingface.co/ggml-org/Qwen2.5-VL-3B-Instruct-GGUF) · [llama.cpp multimodal setup](https://github.com/ggml-org/llama.cpp/blob/master/docs/multimodal.md)

```bash
hf download ggml-org/Qwen2.5-VL-3B-Instruct-GGUF \
  Qwen2.5-VL-3B-Instruct-Q4_K_M.gguf mmproj-Qwen2.5-VL-3B-Instruct-Q8_0.gguf \
  --local-dir /tmp/asimov-vla
llama-server -m /tmp/asimov-vla/Qwen2.5-VL-3B-Instruct-Q4_K_M.gguf \
  --mmproj /tmp/asimov-vla/mmproj-Qwen2.5-VL-3B-Instruct-Q8_0.gguf \
  --host 127.0.0.1 --port 8081 --alias vision-model -c 8192 -np 1 --cache-ram 0
```

Build and start the node from `ros2_ws`.

```bash
source /opt/ros/humble/setup.bash
colcon build --symlink-install --packages-up-to humanoid_vla
source install/setup.bash
ros2 run humanoid_vla vla_node
```

With the camera and [R06-07 scene pipeline](#chapter-06-07-semantic-scene-state) running, watch the result from another sourced terminal with `ros2 topic echo --full-length /ai/vla/proposal std_msgs/msg/String`. Place a red cup in view and send this request from a third terminal. Use a fresh request ID for each attempt.

```bash
ros2 topic pub --once /ai/vla/request std_msgs/msg/String \
  "data: '{\"schema\":1,\"request_id\":\"vla-001\",\"language\":\"en\",\"text\":\"Look at the red cup.\"}'"
```

In the offline ROS check, swapping the red and blue pixels while keeping both cup detections fixed changed the proposed detection index. Two red cups caused an `ambiguous_target` rejection. Missing and expired camera matches caused a `frame_unavailable` rejection. A final R08-01 transcript passed through R08-02 and produced a grasp proposal for the blue cup. The local CPU model spent about 15–17 seconds on two-candidate requests.

#### Chapter 08-06 Skill command decoder

`skill_command_decoder_node` publishes `humanoid_skill_interfaces/msg/SkillCommand` on `/skills/command_candidate`. Each message identifies the request and source, the selected skill, and its typed arguments. The command carries a confirmation flag for walk, grasp, and handover. Consumers use the source and request ID together to correlate requests. Layer 07 covers skill execution and R08-08 covers human confirmation.

| Input | Decoded skills |
| --- | --- |
| `/voice/intent` from R08-02 | `stop_motion`, `walk_to` |
| `/ai/vla/proposal` from R08-05 | `look_at_object`, `grasp_object`, `handover` |
| `/ai/llm/response` from R08-04 with `mode:"skill_command"` | `stop_motion`, `walk_to` |

For VLA proposals, the original frame, stamp, detection index, and class must match an R06-07 scene. The decoder retains up to 75 seconds of scene references by default for delayed inference. A detection index identifies an object only within that acquisition. The skill executor must resolve the target against current perception before using it. `/ai/skill_decoder/status` reports decoded, rejected, and duplicate inputs.

Build and start the decoder from `ros2_ws`.

```bash
source /opt/ros/humble/setup.bash
colcon build --symlink-install --packages-up-to humanoid_skill_command_decoder humanoid_llm_bridge
source install/setup.bash
ros2 run humanoid_skill_command_decoder skill_command_decoder_node
```

With the R08-04 server and bridge running, watch `ros2 topic echo /skills/command_candidate humanoid_skill_interfaces/msg/SkillCommand` in another sourced terminal on the same ROS domain. Publish this request from a third terminal.

```bash
ros2 topic pub --once /ai/llm/request std_msgs/msg/String \
  "data: '{\"schema\":1,\"request_id\":\"skill-001\",\"mode\":\"skill_command\",\"text\":\"Go to the kitchen.\"}'"
```

The structured model result is a JSON object with exactly `skill` and `destination`. A named destination uses `walk_to`. A stop uses `stop_motion` with an empty destination, and `none` represents no supported skill. The example yields a `walk_to` candidate with destination `kitchen` and `requires_confirmation: true`.

The offline ROS check decoded Korean stop and English walk transcripts through R08-02, a named walk through the local R08-04 model, and a camera-grounded grasp through the local R08-05 model. It also verified that a newer scene does not replace a proposal's original acquisition, and that duplicate, mismatched, and incomplete inputs produce no command candidate.

#### Chapter 08-07 Task memory

`task_memory_node` records typed R08-06 candidates from `/skills/command_candidate`. Each task is keyed by `source` and `request_id`. The record keeps the original skill, destination or object name, confirmation flag, and any camera detection reference. It also stores the latest observed state, reason, and record timestamps.

Candidates start in `proposed`. The update service records `confirmed`, `running`, or a terminal outcome such as `succeeded`, `failed`, `rejected`, or `canceled`. An exact retry leaves the record unchanged. Updates cannot move a finished task back to an active state. Layer 07 and R08-08 can report observed changes using the same source and request ID.

R08-08 sets `verify_candidate` on its updates. Task memory compares the full typed command and updates only the original task in `proposed` state, in one transaction.

SQLite retains the 512 most recently updated tasks by default and uses database write order to track recency through system clock adjustments. Existing task databases upgrade automatically. The file is `$XDG_STATE_HOME/humanoid_robot/task_memory.sqlite3` when `XDG_STATE_HOME` is set, or `~/.local/state/humanoid_robot/task_memory.sqlite3` otherwise. Override `database_path` or `max_tasks` at startup.

Build and start the node from `ros2_ws`.

```bash
source /opt/ros/humble/setup.bash
colcon build --symlink-install --packages-up-to humanoid_task_memory
source install/setup.bash
ros2 run humanoid_task_memory task_memory_node
```

Start task memory before sending the R08-06 example request. In another sourced terminal on the same ROS domain, query recent tasks or look up that exact command.

```bash
ros2 service call /ai/task_memory/get humanoid_skill_interfaces/srv/GetTaskMemory \
  "{limit: 5}"
ros2 service call /ai/task_memory/get humanoid_skill_interfaces/srv/GetTaskMemory \
  "{source: llm, request_id: skill-001}"
```

To record that the example ended, call the update service and repeat the exact lookup.

```bash
ros2 service call /ai/task_memory/update humanoid_skill_interfaces/srv/UpdateTaskMemory \
  "{source: llm, request_id: skill-001, state: canceled, reason: 'example ended'}"
```

The offline ROS check stored a Korean walk command and a grounded grasp candidate through R08-06. After an abrupt restart, it recovered the original camera reference and the walk's simulated outcome. It also verified duplicate updates, terminal-state protection, recent-task ordering, and bounded retention.

The retention regression test moved the system clock backward while recording and updating tasks. A separate ROS check opened a copy of an earlier task database, preserved the stored records and their order, and added a new task after the upgrade.

#### Chapter 08-08 Human confirmation

`human_confirmation_node` receives R08-06 candidates on `/skills/command_candidate`. Walk, grasp, handover, and any supported candidate flagged for confirmation receive an operator review. An unflagged stop or look command passes through immediately. Layer 07 uses `/skills/command_ready` as its typed input after the confirmation stage.

The status topic `/ai/confirmation/status` carries the full command under review, an expiring confirmation ID, and the result. The operator submits `approve` or `reject` to `/ai/confirmation/decide`. Approval first records a matching transition in R08-07 task memory, then releases the original command. Rejected or expired reviews produce no ready command. Reviews expire after 30 seconds by default. Set the startup parameter `confirmation_timeout_sec` to change the review window.

Build from `ros2_ws`.

```bash
source /opt/ros/humble/setup.bash
colcon build --symlink-install --packages-up-to humanoid_task_memory humanoid_human_confirmation
source install/setup.bash
```

Run task memory and the confirmation node in separate sourced terminals on the same ROS domain.

```bash
ros2 run humanoid_task_memory task_memory_node
```

```bash
ros2 run humanoid_human_confirmation human_confirmation_node
```

Send the R08-06 walk example, then list the pending reviews. Check the named destination and copy the confirmation ID. Replace `COPY_ID_HERE` in the next command with that ID.

```bash
ros2 service call /ai/confirmation/pending humanoid_skill_interfaces/srv/GetPendingConfirmations '{}'
ros2 service call /ai/confirmation/decide humanoid_skill_interfaces/srv/DecideSkillConfirmation \
  "{confirmation_id: 'COPY_ID_HERE', decision: approve}"
```

Use `decision: reject` to decline. Watch the final status or ready command in separate sourced terminals before sending a request.

```bash
ros2 topic echo /ai/confirmation/status humanoid_skill_interfaces/msg/SkillConfirmation
ros2 topic echo /skills/command_ready humanoid_skill_interfaces/msg/SkillCommand
```

The offline ROS check held a decoded walk until its exact candidate was approved and recorded in task memory. It verified rejection, late and duplicate decisions, expiration with the ROS simulation clock paused, and replay protection after restarting the confirmation node. A Korean stop still passed through while task memory was offline.

#### Chapter 08-09 Dashboard AI Tasks

Open **AI Tasks** in the existing dashboard to review pending skill requests. Each review shows the skill, destination or object, request ID, remaining review time, and camera detection reference when available. The page shows the final decision from R08-08 and the task history from R08-07. An approval submission may appear before the final decision arrives.

Start the [Windows development dashboard](#21-start-the-windows-development-dashboard) and the [R08-07 task memory](#chapter-08-07-task-memory) and [R08-08 confirmation](#chapter-08-08-human-confirmation) nodes on the same ROS domain. Open the dashboard through `http://127.0.0.1:8002` or `http://localhost:8002` to use Approve and Reject. Remote dashboard sessions can view task state. Submit the [R08-06 example](#chapter-08-06-skill-command-decoder) to verify a pending review.

The backend uses `GET /api/ai/skills` for review status and task history and `POST /api/ai/confirmations/{confirmation_id}/decision` for operator decisions. Confirmation release and task-state updates follow the existing ROS services.

The browser test approved a walk and declined a grasp. Only the walk reached `/skills/command_ready`. The test also checked the narrow-screen layout, task history while the confirmation node was offline, and rendering of the MuJoCo robot from the refreshed dashboard bundle.

The 47-package workspace build and the later speech-to-text build passed in separate runs. The current perception milestone is **06-02.17 — verify segmentation with a real camera**.

This repository is designed so the same overall architecture can be used during:
![image](docs/Robot%20architecture.png)

- WSL2 development
- MuJoCo simulation
- virtual NanoPC / Jetson testing
- real NanoPC T6 deployment
- real Jetson Orin NX deployment
- real ENCOS motor control

---

## 1. What this project does

The project combines several major systems into one robot platform:

- **23-joint humanoid position control**
- **ENCOS motor control over USB-CAN**
- **ROS 2 control + JointTrajectoryController**
- **MuJoCo simulation**
- **Intel RealSense D435i**
- **SLAMTEC LPX-T1M4 LiDAR**
- **Seeed ReSpeaker XVF3800 microphone array**
- **speaker output**
- **IMU**
- **BMS / power monitoring**
- **physical E-stop**
- **Futaba RC shutdown request**
- **state estimation**
- **fall observation**
- **thermal monitoring**
- **SLAM and perception**
- **FastAPI backend**
- **React dashboard**
- **distributed NanoPC / Jetson / WinDevPC architecture**
- **offline deployment workflow**

The main goal is to make the robot easy to develop, test, validate, and finally deploy to physical hardware.

### Development roadmap and course structure

The course follows the robot architecture from development infrastructure through human interaction. Each layer contains nodes or hardware components, and each component is covered in numbered substeps. The roadmap describes the intended scope of the project and includes planned components.

| Layer | Area | Scope |
| --- | --- | --- |
| 00 | Development foundation | Robot description, shared configuration, runtime startup, rosbag recording, dataset preparation, simulation, and Docker |
| 01 | Physical hardware | ENCOS actuators, onboard and development computers, cameras, LiDAR, IMU, audio, contact sensors, power, and physical E-stop |
| 02 | Hardware drivers | ROS 2 interfaces for actuators, sensors, audio, power, and E-stop status |
| 03 | State processing | Joint-state aggregation, TF, body-state estimation, contact estimation, power monitoring, fall detection, and hardware diagnostics |
| 04 | Safety | Motion command gate, joint limits, force and torque limits, thermal monitoring, and emergency stop handling |
| 05 | Low-level control | `ros2_control`, joint-state broadcasting, position trajectory execution, hand control, Whole-Body Position Control, balance, and walking |
| 06 | Perception, navigation, and manipulation | YOLO object detection and segmentation, depth-based pose estimation, scene understanding, SLAM, localization, navigation, and MoveIt |
| 07 | Skill manager and skills | Skill discovery and execution, looking at objects, reaching, grasping, grasp verification, handover, walking, and stopping motion |
| 08 | AI, voice, VLA, and human interaction | Speech recognition, voice commands, scene prompts, language models, vision-language-action, skill command decoding, task memory, and human confirmation |

Node lessons cover purpose, inputs and outputs, package structure, implementation, registration, build, simulated testing, ROS topic and log checks, hardware validation, and success criteria. Hardware lessons cover the component, wiring, driver, ROS interface, testing, and safety.

**Current course focus** is Layer 06-02, `yolo_segmentation_node`, which detects objects and produces pixel-level masks. The [chapter outline](docs/00.overview.md#current-course-position) starts at **06-02.1** and covers model setup, ROS 2 integration, camera testing, and deployment.

---

# 2. Quick Start

## 2.1 Start the Windows development dashboard

Run this from WSL after building the ROS 2 workspace. The script loads ROS 2 Humble and the workspace, starts the dashboard and ROS bridges, and checks readiness.

```bash
cd ~/robot_project/humanoid_robot
bash runtime/windevpc.sh
```

Open [the dashboard](http://127.0.0.1:8002). To stop the dashboard and its bridges, run `bash runtime/windevpc_clean.sh` from the project root.

## 2.2 Start the NanoPC MuJoCo runtime

Run this on the NanoPC MuJoCo test setup. MuJoCo owns the motion-controller interfaces, and the script also starts the physical I²C BMS driver.

```bash
cd ~/robot_project/humanoid_robot
bash runtime/nanopc_mujoco.sh
```

To stop the NanoPC runtime, run `bash runtime/nanopc_cleanup.sh` from the project root on the same machine.

## 2.3 Record and replay a ROS bag

From the project root, start recording after the publisher is running. Press **Ctrl+C** to finish recording and write the bag metadata. Use a new output directory for each recording.

```bash
bash runtime/rosbag.sh record /tmp/robot-joint-states /joint_states
bash runtime/rosbag.sh info /tmp/robot-joint-states
```

Recording defaults to ROS domain 20. Playback defaults to localhost on domain 21 so you can inspect the bag in a separate ROS graph. Start the listener before playing the bag.

```bash
# Terminal A
source /opt/ros/humble/setup.bash
ROS_DOMAIN_ID=21 ROS_LOCALHOST_ONLY=1 ros2 topic echo /joint_states sensor_msgs/msg/JointState

# Terminal B
ROS_DOMAIN_ID=21 ROS_LOCALHOST_ONLY=1 bash runtime/rosbag.sh play /tmp/robot-joint-states /joint_states
```

Omit the topic list to record or replay the default telemetry set, which includes `/joint_states`, `/pelvis_imu_broadcaster/imu`, `/clock`, `/tf`, and `/tf_static`. Pass other topic names explicitly when recording and replaying them.

---

# 3. Recommended terminal setup

For normal development, it is easier to use separate terminals.

## Terminal A — Dashboard startup

```bash
cd ~/robot_project/humanoid_robot
bash runtime/windevpc.sh
```

## Terminal B — ROS validation

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source ~/robot_project/humanoid_robot/ros2_ws/install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0

ros2 node list
```

## Terminal C — Topic monitoring

Example:

```bash
ros2 topic echo \
  /dashboard_bridge/position_action/state \
  std_msgs/msg/String
```

## Browser

```text
http://127.0.0.1:8002
```

---

# 4. Project directory

Main project:

```text
/home/member1/robot_project/humanoid_robot
```

ROS 2 workspace:

```text
/home/member1/robot_project/humanoid_robot/ros2_ws
```

Dashboard backend:

```text
/home/member1/robot_project/humanoid_robot/dashboard/backend
```

Dashboard frontend:

```text
/home/member1/robot_project/humanoid_robot/dashboard/frontend
```

Database:

```text
dashboard/backend/data/dashboard.db
```

---

# 5. Main architecture

The project is designed as a distributed robot system.

```text
                         ┌──────────────────────────┐
                         │      Windows Dev PC      │
                         │                          │
                         │ React Dashboard          │
                         │ FastAPI Backend          │
                         │ Development / Testing    │
                         └────────────┬─────────────┘
                                      │
                                      │ ROS 2 DDS
                                      │
             ┌────────────────────────┼────────────────────────┐
             │                        │                        │
             ▼                        ▼                        ▼
   ┌──────────────────┐    ┌────────────────────┐   ┌──────────────────┐
   │    NanoPC T6     │    │  Jetson Orin NX   │   │     Sensors      │
   │                  │    │                    │   │                  │
   │ Motor control    │    │ Perception         │   │ RealSense D435i │
   │ ENCOS driver     │    │ Object detection   │   │ LPX-T1M4 LiDAR  │
   │ ros2_control     │    │ Face recognition   │   │ XVF3800 mic     │
   │ Power            │    │ Emotion detection  │   │ Speaker         │
   │ Shutdown         │    │ STT / TTS          │   │ IMU             │
   │ Safety support   │    │ SLAM               │   │ BMS             │
   └────────┬─────────┘    └────────────────────┘   └──────────────────┘
            │
            │ USB-CAN × 2
            ▼
   ┌──────────────────┐
   │   ENCOS Motors   │
   │                  │
   │ 23 command joints│
   │ Position control │
   └──────────────────┘
```

---

# 6. Main computers

## Windows Dev PC

Used for:

- software development
- WSL2
- Docker builds
- dashboard
- simulation
- Git
- offline package preparation

## NanoPC T6

Planned role:

- ENCOS hardware control
- ros2_control
- motor communication
- power monitoring
- shutdown coordination
- Futaba interface
- hardware GPIO
- low-level robot control

Target OS:

```text
Ubuntu 22.04 ARM64
```

## Jetson Orin NX

Planned role:

- perception
- RealSense processing
- object detection
- face recognition
- emotion recognition
- speech recognition
- text-to-speech
- SLAM
- AI workloads

Target platform:

```text
JetPack 6.2.2
```

## Chapter 01-02 computer acceptance checks

Run these commands in WSL on the Windows Dev PC and in a terminal on each robot computer. Record each hostname, architecture, and LAN address.

```bash
hostname
uname -m
ip -brief address
source /opt/ros/humble/setup.bash
printenv ROS_DISTRO
export ROS_DOMAIN_ID=20 ROS_LOCALHOST_ONLY=0 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
```

Verify that `ROS_DISTRO` prints `humble`. Open a subscriber terminal on each of the other two computers before starting the publisher:

```bash
# On both receiving computers
timeout 20s ros2 topic echo /chapter_01_02/computer_check std_msgs/msg/String --once

# On the sending computer
ros2 topic pub --rate 1 /chapter_01_02/computer_check std_msgs/msg/String \
  "{data: 'hello from $(hostname)'}"
```

Both receivers should print the sender's hostname. Stop the publisher with Ctrl+C and repeat with each computer as the sender. This gives six directed communication checks. Run the following role checks once communication is working.

| Computer | Check | Expected result |
| --- | --- | --- |
| Windows Dev PC | Start `bash runtime/windevpc.sh` and run `curl -fsS http://127.0.0.1:8002/api/health`. | The dashboard reports healthy. |
| NanoPC T6 | With the ENCOS adapter attached, run `lsusb` and `ip -brief link`. | The adapter and its SocketCAN interface appear. |
| Jetson Orin NX | With the RealSense attached, run `lsusb`. | The camera appears in the USB inventory. |

The chapter is complete when all three machines pass the ROS checks and their role checks.

---

# 7. ROS 2 configuration

ROS version:

```text
ROS 2 Humble
```

Ubuntu:

```text
Ubuntu 22.04
```

ROS domain:

```text
20
```

Environment:

```bash
source /opt/ros/humble/setup.bash
source ~/robot_project/humanoid_robot/ros2_ws/install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
```

---

# 8. Build the workspace

## Build everything

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash

colcon build \
  --symlink-install
```

Then:

```bash
source ~/robot_project/humanoid_robot/ros2_ws/install/setup.bash
```

## Build one package

Example:

```bash
colcon build \
  --packages-select humanoid_dashboard_bridge \
  --symlink-install
```

---

# 9. Robot joints

The robot currently uses:

```text
23 command joints
25 state joints
```

The two extra state-only joints are wrist-yaw joints.

## Left leg

```text
left_hip_yaw_joint
left_hip_roll_joint
left_hip_pitch_joint
left_knee_joint
left_ankle_pitch_joint
left_ankle_roll_joint
```

## Right leg

```text
right_hip_yaw_joint
right_hip_roll_joint
right_hip_pitch_joint
right_knee_joint
right_ankle_pitch_joint
right_ankle_roll_joint
```

## Waist

```text
waist_yaw_joint
```

## Left arm

```text
left_shoulder_pitch_joint
left_shoulder_roll_joint
left_shoulder_yaw_joint
left_elbow_joint
```

## Right arm

```text
right_shoulder_pitch_joint
right_shoulder_roll_joint
right_shoulder_yaw_joint
right_elbow_joint
```

## Neck

```text
neck_yaw_joint
neck_pitch_joint
```

## State-only joints

```text
left_wrist_yaw
right_wrist_yaw
```

---

# 10. Motor control

The production controller is:

```text
JointTrajectoryController
```

The robot uses **position control**.

Simulation:

```text
MuJoCo position actuators
```

Real robot:

```text
ENCOS internal position control
```

Control chain:

```text
Dashboard / Motion Generator
          ↓
JointTrajectory
          ↓
JointTrajectoryController
          ↓
ros2_control
          ↓
ENCOS SystemInterface
          ↓
USB-CAN
          ↓
ENCOS servo motors
```

---

# 11. ENCOS motor driver

ROS 2 hardware plugin:

```text
encos_driver/EncosSystemInterface
```

The full-23 position runtime uses two USB-CAN adapters. The trajectory controller claims 23 **position** command interfaces. The ENCOS plugin exposes position, velocity, and additional feedback through `ros2_control`. It uses the [compiled motor map](ros2_ws/src/encos_driver/include/encos_driver/encos_motor_map.hpp) and loads joint direction and offset from the [calibration file](data/calibration/encos_calibration.yaml). The separate `encos_driver_node` uses `robot1_2usbcan.yaml` by default for the topic-based impedance path.

## Chapter 02-01 driver acceptance

Build and test the driver from the ROS workspace:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source /opt/ros/humble/setup.bash
PYTHONNOUSERSITE=1 colcon build --symlink-install --packages-up-to encos_driver
source install/setup.bash
colcon test --packages-select encos_driver
colcon test-result --test-result-base build/encos_driver --verbose
```

The protocol suite checks encoding, decoding, and fault handling without a motor. Use the [ENCOS runtime guide](ros2_ws/src/encos_driver/README.md) for VCAN and for inspecting an already-running physical NanoPC session. Physical acceptance requires fresh feedback from the intended motor addresses. A running controller manager can also indicate offline mode.

## Chapter 02-02 non-ENCOS actuator inventory

This chapter covers actuators using a protocol other than ENCOS. The current position-control runtime assigns all 23 commanded joints to the ENCOS plugin. The two wrist-yaw joints are state-only. [Active ENCOS map](ros2_ws/src/encos_driver/include/encos_driver/encos_motor_map.hpp)

Run the reference joint-map audit from the project root:

```bash
python3 ros2_ws/src/humanoid_hardware/scripts/validate_asimov_v1_joint_map.py
```

The audit checks the structure of the 25-joint reference map. The hardware registry's MYACTUATOR profile is provisional, and this checkout has no standalone generic actuator driver. To implement one, record the intended joint, exact actuator model, firmware, and verified transport and protocol. Confirm the hardware requirements before adding a command interface. [Reference joint map](ros2_ws/src/humanoid_hardware/config/asimov_v1_joint_map.yaml) · [Provisional registry](ros2_ws/src/humanoid_hardware/config/aimov_v1_actuators.yaml)

---

# 12. Controllers

Check controllers:

```bash
ros2 control list_controllers
```

Typical active controllers:

```text
joint_state_broadcaster
pelvis_imu_broadcaster
position_trajectory_controller
```

Check interfaces:

```bash
ros2 control list_hardware_interfaces
```

Expected command interfaces:

```text
23 position command interfaces
```

## Chapter 05-01 controller-manager verification

`/controller_manager` loads the hardware interface, manages controller startup and shutdown, and assigns command interfaces to active controllers. The MuJoCo position launch loads simulation hardware. The NanoPC CAN runtime loads the ENCOS hardware interface.

For an isolated check, source the built workspace in two terminals and use the same ROS settings:

```bash
export ROS_DOMAIN_ID=91 ROS_LOCALHOST_ONLY=1 RMW_IMPLEMENTATION=rmw_fastrtps_cpp

# Terminal A
ros2 launch humanoid_mujoco asimov_mujoco_position_runtime.launch.py

# Terminal B
ros2 control list_controllers --claimed-interfaces
ros2 control list_hardware_interfaces
ros2 topic echo /joint_states sensor_msgs/msg/JointState --once --field name
```

Wait for `joint_state_broadcaster`, `pelvis_imu_broadcaster`, and `position_trajectory_controller` to become active. Check that the trajectory controller owns exactly the 23 configured `position` command interfaces and that the two broadcasters claim no command interfaces. The joint-state message contains 25 names, including the two state-only wrist joints. [Position controller configuration](ros2_ws/src/humanoid_mujoco/config/layer05_03_position_control/position_trajectory_controller.yaml)

Stop the launch with Ctrl+C. A fresh ROS graph should no longer show the isolated controller manager or a joint-state publisher. This check reads controller and state information without sending a trajectory.

## Chapter 05-02 joint-state broadcaster verification

`joint_state_broadcaster` reads the hardware state interfaces and publishes `/joint_states` and `/dynamic_joint_states`. The 25 reported joints include both wrist-yaw joints. The other 23 joints also have position command interfaces in the MuJoCo position runtime.

For an isolated simulation, run the Chapter 05-01 MuJoCo launch and wait for the controllers to become active. On the NanoPC, the full MuJoCo runtime entry point is [`runtime/nanopc_mujoco.sh`](runtime/nanopc_mujoco.sh), which also starts hardware-dependent nodes. From the repository root in a second terminal with the same sourced ROS workspace and ROS domain settings, run:

```bash
python3 ros2_ws/src/humanoid_mujoco/tools/validate_joint_state_inventory.py --command-interface position
python3 ros2_ws/src/humanoid_mujoco/tools/validate_joint_state_ownership.py
```

Both checks should print `RESULT: PASS`. The inventory checks the exact joint set, position, velocity and effort state interfaces, finite readings, and message structure. The ownership check confirms that `/joint_state_broadcaster` is the sole publisher of both topics. These checks do not send motion goals. The inventory validator defaults to effort commands when run without `--command-interface`.

---

# 13. Main trajectory action

Controller action:

```text
/position_trajectory_controller/follow_joint_trajectory
```

Safety-gated application action:

```text
/humanoid/control/follow_joint_trajectory
```

Inspect:

```bash
ros2 action info \
  /humanoid/control/follow_joint_trajectory
```

## Chapter 05-03 joint trajectory controller verification

The controller executes timed position goals for all 23 commandable joints and uses position and velocity feedback. Every point supplies positions for the same joint set. Applications submit goals through the public action, where the joint-limit gate checks authorization before forwarding them to the controller. [Controller configuration](ros2_ws/src/humanoid_mujoco/config/layer05_03_position_control/position_trajectory_controller.yaml) · [Motion qualification](docs/qualification/layer_09_07_07_10_06_software_closure.md)

On the NanoPC, the [MuJoCo runtime script](runtime/nanopc_mujoco.sh) starts the controller, state pipeline, joint-limit checker, and public action. For an isolated MuJoCo check, use the Chapter 05-01 simulation launch and start each of the following in its own terminal with the same sourced ROS workspace and ROS domain settings.

```bash
ros2 launch humanoid_state_estimation asimov_complete_layer03_pipeline.launch.py \
  input_profile:=mujoco use_sim_time:=true
ros2 run humanoid_safety joint_limit_checker_node
ros2 launch humanoid_safety position_trajectory_safety_gate.launch.py
```

With the MuJoCo controller active and `effective_authorization` true in `/humanoid/safety/position_trajectory_gate_status`, run the motion check from the repository root in a separate terminal.

```bash
python3 ros2_ws/src/humanoid_motion_library/scripts/mujoco_dry_run_trajectory.py
```

The check starts from the measured pose, commands the simulated left elbow 0.010 rad higher at two seconds, then commands the starting pose at four seconds. It requires a `SUCCEEDED` action result, error code 0, and a fresh elbow reading within 0.020 rad of the starting position. The chapter run measured 0.00920 rad of elbow travel and 0.00039 rad of return error. The controller also rejected a one-joint goal.

## Chapter 05-04 hand controller

The hand controller previews finger trajectories for the planned six actuated joints per hand. The current ASIMOV URDF and MuJoCo model end at the wrists. The preview uses the proposed limits and has no actuator connection. [Hand design contract](ros2_ws/src/humanoid_control/config/asimov_v1_hand_control_contract.yaml) · [Joint names and limits](ros2_ws/src/humanoid_control/config/asimov_v1_hand_joint_contract.yaml)

From the repository root, build the package inside the ROS workspace and start the standalone preview.

```bash
(cd ros2_ws && source /opt/ros/humble/setup.bash && \
  PYTHONNOUSERSITE=1 colcon build --symlink-install --packages-select humanoid_control)
bash runtime/hand_candidate_preview.sh
```

Each hand uses `trajectory_msgs/msg/JointTrajectory` on its own `/humanoid/hand/<side>/trajectory_request` and `/humanoid/hand/<side>/trajectory_candidate` topics, where `<side>` is `left` or `right`. Each request supplies the six joint names once, a position-only starting pose at zero seconds, and at least one target point. Point times must increase strictly and the header timestamp must be zero. The node checks position limits and velocity limits for each linear segment, then publishes the candidate in contract order.

To preview a left index-finger movement, listen for the candidate in a second terminal with the same sourced ROS workspace and ROS domain settings.

```bash
ros2 topic echo --once /humanoid/hand/left/trajectory_candidate
```

From another terminal with the same ROS settings, publish a two-point request.

```bash
ros2 topic pub --once /humanoid/hand/left/trajectory_request trajectory_msgs/msg/JointTrajectory \
  '{joint_names: [left_thumb_abduction_joint, left_thumb_flexion_joint, left_index_flexion_joint, left_middle_flexion_joint, left_ring_flexion_joint, left_little_flexion_joint], points: [{positions: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]}, {positions: [0.0, 0.0, 0.4, 0.0, 0.0, 0.0], time_from_start: {sec: 1}}]}'
```

An invalid request logs a rejection and publishes no candidate. Physical execution requires qualified actuators and limits, live hand feedback, and the safety validation specified in the hand design contract.

## Chapter 05-05 whole-body position control

WBPC uses measured joint positions, pelvis IMU orientation, and a standing-balance correction to generate bounded position references for the 23 commandable joints. It captures the measured pose as its starting baseline. The downstream motion path uses the Chapter 05-03 position trajectory controller and the ENCOS drive's internal position control. [WBPC implementation](ros2_ws/src/humanoid_wbpc_controller/src/wbpc_ros2_node.cpp)

Build `humanoid_balance_controller` and `humanoid_wbpc_controller` in the ROS workspace. For reference verification, start the Chapter 05-01 MuJoCo position launch. Start each state and balance command below in its own terminal from the repository root with the same sourced ROS workspace and isolated domain settings.

```bash
ros2 launch humanoid_state_estimation asimov_complete_layer03_pipeline.launch.py \
  input_profile:=mujoco use_sim_time:=true
ros2 launch humanoid_contact_estimation contact_state_builder.launch.py use_sim_time:=true
ros2 run humanoid_control kinematic_com_estimator_node --ros-args \
  --params-file ros2_ws/src/humanoid_control/config/asimov_v1_kinematic_com_estimator.yaml \
  -p use_sim_time:=true
ros2 run humanoid_control odom_com_fusion_node --ros-args \
  --params-file ros2_ws/src/humanoid_control/config/asimov_v1_odom_com_fusion.yaml \
  -p use_sim_time:=true
bash runtime/standing_balance_mujoco.sh
```

Start the WBPC reference check from the repository root in another terminal.

```bash
bash runtime/wbpc_mujoco_reference.sh
```

Inspect `/humanoid/control/wbpc/status` for `solution_valid=true` and `direct_jtc_enable=false`. The `/humanoid/control/wbpc/reference` topic carries a 23-joint position and velocity point. The reference check keeps direct trajectory publication disabled. When balance input becomes stale, reference generation stops.

The live MuJoCo check captured eight valid 23-joint references with a maximum offset of 0.008 rad from the captured pose. Stopping the fused COM stream caused both the balance corrections and WBPC references to stop.

## Chapter 05-06 standing balance controller

The standing-balance controller uses the fused center-of-mass (COM) position, velocity, and height above the support plane during double support. It computes the linear inverted pendulum frequency `omega0 = sqrt(9.81 / height)` and the divergent component of motion `DCM = COM + COM_velocity / omega0` in the horizontal plane. With the current unit feedback gain, the correction is `DCM_reference - DCM`. WBPC consumes that correction when generating joint position references.

Start the MuJoCo position launch and the state, contact, COM, and balance processes from [Chapter 05-05](#chapter-05-05-whole-body-position-control). In another terminal with the same ROS settings, inspect the balance status.

```bash
ros2 topic echo --once /humanoid/control/balance/status
```

After double support qualifies, check for `runtime_valid=true` and `com_velocity_source=ODOM_COM_STATE`. In the reference check, direct JTC publishing is disabled. If the fused COM stream stops, the controller reports `runtime_valid=false`, `reason=STALE_COM`, and a zero correction. WBPC then stops producing new references. Fresh, valid COM input allows reference generation to resume.

The MuJoCo check verified the reported DCM and correction before and after setting the reference to 0.012 m forward and 0.006 m right. Stopping and restarting COM fusion confirmed that WBPC references stopped and recovered. The check observed no messages on the direct JTC command topic.

## Chapter 05-07 walking controller

The walking preview uses fresh, qualified double support and the measured ankle pose in `base_footprint`. It generates one 0.60-second swing path with 13 poses and a nominal 35 mm ankle lift. The requested planar velocity sets the endpoint displacement and yaw change. Positive lateral requests preview the left ankle. Forward, turning, and rightward requests without a positive lateral component preview the right ankle.

Build `humanoid_control` in the ROS workspace. Start the Chapter 05-01 MuJoCo position launch and the Layer 03 state and contact launches from [Chapter 05-05](#chapter-05-05-whole-body-position-control). Use the same sourced ROS workspace and isolated domain in every terminal. From the repository root, start the preview.

```bash
bash runtime/walking_preview.sh --preview
```

In a second terminal, listen for the right ankle path.

```bash
ros2 topic echo --once /humanoid/control/walking/preview/right_ankle
```

Once double support is valid, request a forward preview from another terminal.

```bash
ros2 topic pub --once /humanoid/control/walking/preview_velocity geometry_msgs/msg/Twist \
  '{linear: {x: 0.10}}'
```

This request previews a 60 mm forward displacement. Accepted requests publish a `nav_msgs/msg/Path` for the selected ankle. The `/humanoid/control/walking/preview/status` topic reports acceptance or the reason for rejection. The preview rejects zero, nonplanar, nonfinite, and out-of-bounds velocities. The absolute preview limits are 0.20 m/s forward, 0.10 m/s lateral, and 0.40 rad/s yaw. The preview publishes ankle paths for inspection. Support transfer and conversion to 23-joint position references through WBPC are pending.

The MuJoCo test verified both ankle paths, 50 ms sample spacing, the requested displacement and yaw, and the nominal lift. The touchdown pose used the starting ankle height. Stopping the contact stream prevented new previews.

### Walking execution acceptance

The standalone walking qualification solves bounded leg poses for an alternating step pair. It transfers load toward the stance foot before each swing and holds a double-support pose after touchdown. The forward gait gives the swing ankle room to pitch in flight, restores its contact orientation for touchdown, and reserves joint travel for tracking under load. The floating-base MuJoCo model executes all 23 joint targets through its native position actuators. The tool reads foot contact forces, ankle height, and pelvis pose to evaluate motion.

From the repository root, run with a Python environment that has MuJoCo, NumPy, SciPy, and PyYAML.

```bash
OPENBLAS_NUM_THREADS=1 python3 ros2_ws/src/humanoid_mujoco/tools/validate_position_walking.py \
  --direction forward --require-ros-margin
```

Pass `--direction all` to test forward, left, right and backward from separate standing resets. Pass `--cycles 3` to try three consecutive step pairs using the actual simulator state after each pair. With `--require-ros-margin`, either a physics failure or an excursion by the measured or commanded joints into the warning margin returns a failing exit status. The distance test always requires the margin check.

Run the 20 m forward test with the viewer from the repository root:

```bash
bash runtime/walking_preview.sh
```

For the headless run:

```bash
bash runtime/walking_preview.sh --headless
```

The distance test uses a 43 mm forward foot-placement target and alternates the original and mirrored leg references to limit heading drift. Between step pairs it blends from measured joint positions and retains the simulated robot and its contact state. It reports forward distance along the initial course and counts only qualified step pairs. The viewer uses the same native MuJoCo actuators as the headless test.

The original 32.23 mm step target reached **20.0844 m forward** over **201 step pairs** without resetting the simulator. The pelvis ended 1.2963 m left of the starting line. Every pair passed the contact and ROS joint-limit margin checks, and the robot ended in double support.

The 43 mm step target reached **20.0695 m forward** headlessly over **174 step pairs**. All pairs passed the contact and ROS joint-limit margin checks. The pelvis ended 4.1131 m right of the starting line, with both feet planted.

To request individual cycles through the walking node, start `bash runtime/walking_preview.sh --simulation` and subscribe to `/humanoid/control/walking/simulation/status`. Send a direction from a second ROS terminal.

```bash
ros2 topic pub --once /humanoid/control/walking/simulation/direction std_msgs/msg/String '{data: forward}'
```

This entry point runs each cycle in a fresh standalone MuJoCo instance. A physics pass with a ROS margin failure reports `unqualified`.

| Direction | Current single-cycle result |
| --- | --- |
| Forward | Passed. The pelvis advanced 135 mm with 26 mm of rightward drift. Both steps and the ROS joint-limit margin qualified. |
| Left | Failed. The first touchdown did not qualify and the pelvis drifted right by 9.7 mm. |
| Right | Failed. The first touchdown did not qualify and the pelvis drifted left by 12.7 mm. |
| Backward | Failed. Both feet moved backward and both steps qualified, but the pelvis advanced 23.5 mm. |

| Swing foot | Stance load before swing | Measured ankle lift | Qualified single support |
| --- | --- | --- | --- |
| Right | 83.2% of body weight | 68.5 mm | 0.28 s |
| Left | 88.3% of body weight | 75.7 mm | 0.32 s |

For live ROS simulation, build the MuJoCo, state estimation, and safety packages and their workspace dependencies. From `ros2_ws` with the ROS underlay sourced, run:

```bash
colcon build --packages-up-to humanoid_mujoco humanoid_state_estimation humanoid_safety
```

From the repository root, the following command runs one forward step pair through ROS. It starts the MuJoCo viewer, Layer 03 state pipeline, joint-limit checker, and simulation safety gate on local ROS domain 219, then waits for authorization and stops its processes when it finishes.

```bash
ROS_DOMAIN_ID=219 bash runtime/walking_preview.sh --ros-simulation --bringup --viewer
```

If domain 219 is in use, pick another unused domain with `ROS_DOMAIN_ID=220 bash runtime/walking_preview.sh --ros-simulation --bringup --viewer`. Omit `--viewer` for headless execution. To use a stack that is already running, use the same ROS settings as that stack and run:

```bash
bash runtime/walking_preview.sh --ros-simulation
```

The qualification tool verifies the active MuJoCo hardware interface and the simulation safety gate before submitting a forward pair. The public action succeeded in headless MuJoCo. The ROS path executes the gait through the position trajectory controller. WBPC swing execution and physical qualification remain open.

The stored `walk_forward_cycle` uses dashboard seed poses with 20 joint positions. The current trajectory contract requires 23. The seed omits `waist_yaw_joint` and both shoulder yaw joints. Seven of the eight cycle waypoints also specify a positive right-knee angle. The right-knee lift target is +0.55 rad and the MuJoCo position model allows −1.50 to 0 rad. [Stored gait](motions/actions/walk_forward_cycle.yaml) · [Dashboard seed poses](dashboard/backend/app/database.py) · [MuJoCo position model](ros2_ws/src/humanoid_mujoco/models/asimo/xmls/asimov_integration_position.xml)

In isolated MuJoCo, the public trajectory gate rejected all eight stored waypoints in a single goal, reporting `JOINT_ORDER_INVALID` and invalid point sizes. The forward request produced an ankle preview while WBPC was generating valid standing references. The preview had no execution subscriber and qualified contact stayed in double support throughout the two-second observation.


---

# 14. Bumpless motion entry

A very important control rule is:

```text
q_des(t0) = q_actual(t0)
```

In simple terms:

> When starting a new motion, begin from the robot's current measured pose.

Do not suddenly jump directly to the first stored pose.

Preferred behavior:

```text
current measured pose
        ↓
smooth bounded transition
        ↓
first action pose
```

This reduces large startup transients.

---

# 15. Motion editor

The dashboard Motion page supports:

- actions
- poses
- creating poses
- deleting poses
- editing joint values
- changing transition duration
- previewing poses
- executing one pose
- executing an action
- stopping an action
- sequential pose execution

A motion action is basically:

```text
Action
├── Pose 1
├── Pose 2
├── Pose 3
└── ...
```

Each pose contains all 23 command-joint positions.

---

# 16. Single-pose execution

Single pose command path:

```text
Dashboard
   ↓
FastAPI
   ↓
/dashboard_bridge/position_trajectory/command
   ↓
dashboard_position_trajectory_client
   ↓
/humanoid/control/follow_joint_trajectory
   ↓
JointTrajectoryController
```

Main topics:

```text
/dashboard_bridge/position_trajectory/command
/dashboard_bridge/position_trajectory/state
/dashboard_bridge/position_trajectory/cancel
```

Node:

```text
/dashboard_position_trajectory_client
```

---

# 17. Multi-pose action execution

Action path:

```text
Motions Dashboard
      ↓
FastAPI
      ↓
/dashboard_bridge/position_action/command
      ↓
dashboard_position_action_client
      ↓
Pose 1
      ↓
dashboard_position_trajectory_client
      ↓
JTC
      ↓
Pose 2
      ↓
...
```

Node:

```text
/dashboard_position_action_client
```

Topics:

```text
/dashboard_bridge/position_action/command
/dashboard_bridge/position_action/state
/dashboard_bridge/position_action/cancel
```

Current pose handoff delay:

```text
0.10 s
```

---

# 18. STOP button and cancellation

The dashboard has a STOP button for position actions.

The cancellation path is:

```text
STOP button
    ↓
POST /api/motions/position/cancel-action
    ↓
FastAPI
    ↓
/dashboard_bridge/position_action/cancel
    ↓
dashboard_position_action_client
    ↓
/dashboard_bridge/position_trajectory/cancel
    ↓
dashboard_position_trajectory_client
    ↓
cancel_goal_async()
    ↓
FollowJointTrajectory goal cancellation
```

Test the cancel API:

```bash
curl -sS \
  -X POST \
  http://127.0.0.1:8000/api/motions/position/cancel-action \
  -H 'Content-Type: application/json' \
  -d '{"request_id":"manual-stop-test"}' \
| python3 -m json.tool
```

Monitor action cancel:

```bash
ros2 topic echo \
  /dashboard_bridge/position_action/cancel \
  std_msgs/msg/String
```

Monitor trajectory cancel:

```bash
ros2 topic echo \
  /dashboard_bridge/position_trajectory/cancel \
  std_msgs/msg/String
```

---

# 19. Safety philosophy

The project intentionally separates:

```text
physical safety
software command authorization
robot monitoring
dashboard operation
```

These are not the same thing.

---

# 20. Software motor-command authorization

The software trajectory gate uses:

```text
JOINT_LIMIT_ONLY
```

That means trajectory commands are authorized based on joint-limit status.

Do **not** use these as software motor-command interlocks:

```text
E-stop
fall state
thermal status
```

---

# 21. Physical E-stop

The physical E-stop is the real authority for motor-power removal.

```text
Physical E-stop
      ↓
joint power removed electrically
```

Important rule:

```text
depends_on_ros = false
```

The physical E-stop must still work if ROS 2 is not running.

---

# 22. Fall detector

Node:

```text
/fall_state_detector_node
```

Topic:

```text
/humanoid/state/fall
```

Current policy:

```text
observation only
```

It is not used to authorize or block trajectory commands.

---

# 23. Thermal monitoring

Node:

```text
/thermal_safety_node
```

Thermal monitoring is used for:

```text
dashboard warning
manual operator response
```

It is not part of the trajectory authorization gate.

When unsafe, the dashboard should clearly highlight:

- the affected joint
- temperature
- joint tab / joint status area

---

# 24. Joint-limit checker

Node:

```text
/joint_limit_checker_node
```

Typical status topic:

```text
/humanoid/safety/joint_limit_status
```

This is the main software condition used for trajectory authorization.

---

# 25. Position trajectory safety gate

Node:

```text
/position_trajectory_safety_gate_node
```

Status topic:

```text
/humanoid/safety/position_trajectory_gate_status
```

Authorization policy:

```text
JOINT_LIMIT_ONLY
```

---

# 26. State topics

Important robot-state topics include:

```text
/joint_states

/humanoid/state/contact
/humanoid/state/fall
/humanoid/state/floating_base
```

Important safety/status topics include:

```text
/humanoid/safety/joint_limit_status
/humanoid/safety/position_trajectory_gate_status
/humanoid/safety/estop_status
```

---

# 27. State-estimation nodes

Typical nodes include:

```text
/humanoid_floating_base_estimator
/humanoid_odometry_publisher
/humanoid_odom_tf_publisher
/humanoid_pelvis_tf_publisher
/humanoid_state_aggregator
/humanoid_state_input_router
/humanoid_state_to_joint_state
```

## Chapter 03-01 state aggregation checks

`humanoid_state_aggregator` validates `/joint_states` and `/pelvis_imu_broadcaster/imu`, reorders the joints to the canonical 25-joint order, and publishes `/humanoid/state/synchronized` at 20 Hz. Diagnostics report freshness, timestamp skew, and synchronization status. Unavailable effort is published as NaN with `effort_valid=false`.

From the built workspace, run the state-processing tests:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source /opt/ros/humble/setup.bash
source install/setup.bash
ROS_DOMAIN_ID=91 ROS_LOCALHOST_ONLY=1 RMW_IMPLEMENTATION=rmw_fastrtps_cpp \
  PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest -q src/humanoid_state_processing/test
```

For a standalone simulation check, source the same workspace and use the same isolated ROS settings in each terminal. Start the canonical MuJoCo launch, then the aggregator:

```bash
# Terminal A
ros2 launch humanoid_mujoco asimov_mujoco_canonical_runtime.launch.py

# Terminal B
ros2 launch humanoid_state_processing humanoid_state_aggregator.launch.py use_sim_time:=true

# Terminal C, from ros2_ws after the simulator publishes joint and IMU data
python3 src/humanoid_state_processing/tools/verify_layer_03_01_20_live_integration.py
```

The verifier checks synchronized state and healthy diagnostics and returns a failing exit code when acceptance fails. The physical runtime uses the system clock. A standalone aggregator is only needed for this check when the active launch has no aggregator.

## Chapter 03-02 articulated TF verification

The TF adapter converts valid synchronized state into `/humanoid/state/joint_states_validated`. The articulated `robot_state_publisher` consumes that topic with the ASIMOV URDF and publishes transforms rooted at `pelvis_link`.

To check the adapter and TF with synthetic state, source the built workspace in both terminals and use an isolated ROS domain:

```bash
export ROS_DOMAIN_ID=91 ROS_LOCALHOST_ONLY=1 RMW_IMPLEMENTATION=rmw_fastrtps_cpp

# Terminal A
ros2 launch humanoid_state_processing asimov_validated_tf_pipeline.launch.py \
  input_topic:=/test/humanoid/state/synchronized \
  validated_joint_states_topic:=/test/humanoid/state/joint_states_validated

# Terminal B, with the same ROS settings
CONTRACT="$(ros2 pkg prefix humanoid_description)/share/humanoid_description/config/asimov_urdf_joint_frame_contract.json"
ros2 run humanoid_state_processing test_humanoid_state_to_joint_state --contract "$CONTRACT"
ros2 run humanoid_state_processing test_asimov_validated_tf_pipeline --contract "$CONTRACT"
```

The synthetic run verified canonical joint ordering, rejection of stale or unsynchronized state, and all **25 articulated transforms**.

For a live audit, use the same isolated ROS settings in each terminal and start the fixed-base MuJoCo sensor fixture, the aggregator, and the validated TF pipeline. Run the audit from `ros2_ws` once validated joint states are publishing. Write the report to a separate directory so the prior acceptance evidence stays available.

```bash
# Terminal A
ros2 launch humanoid_mujoco asimov_mujoco_fixed_base_sensors.launch.py

# Terminal B
ros2 launch humanoid_state_processing humanoid_state_aggregator.launch.py use_sim_time:=true

# Terminal C
ros2 launch humanoid_state_processing asimov_validated_tf_pipeline.launch.py use_sim_time:=true

# Terminal D, from ros2_ws
TF_EVIDENCE="$(mktemp -d /tmp/layer-03-02-evidence.XXXXXX)"
python3 src/humanoid_state_processing/tools/finalize_layer_03_02_tf.py --evidence-dir "$TF_EVIDENCE"
```

The fixed-base run passed **21 checks** and observed all **25 articulated transforms**. It matched 200 synchronized and validated state timestamps at approximately 20 Hz. The verifier returns exit 1 and writes a rejection report if a check fails. In the floating-base run, the adapter rejected `left_ankle_pitch_joint` at about **−0.350 rad** against the validated lower limit of **−0.300 rad**.

## Chapter 03-03 floating-base estimator verification

`humanoid_floating_base_estimator` consumes synchronized joint and pelvis IMU state on `/humanoid/state/synchronized` and support observations on `/humanoid/state/contact`. It publishes `/humanoid/state/floating_base`. Separate publishers use that estimate for `/odom`, `odom → base_footprint`, and `base_footprint → pelvis_link`.

For a fixed-base simulation check, source the built ROS workspace in each terminal and use the same isolated ROS settings. Start these launches in separate terminals:

```bash
export ROS_DOMAIN_ID=91 ROS_LOCALHOST_ONLY=1 RMW_IMPLEMENTATION=rmw_fastrtps_cpp

# Terminal A
ros2 launch humanoid_mujoco asimov_mujoco_fixed_base_sensors.launch.py

# Terminal B
ros2 launch humanoid_state_estimation asimov_complete_layer03_pipeline.launch.py \
  input_profile:=mujoco use_sim_time:=true

# Terminal C
ros2 launch humanoid_contact_estimation contact_state_builder.launch.py use_sim_time:=true
```

From `ros2_ws` in a fourth terminal with the same ROS settings:

```bash
bash src/humanoid_state_estimation/tools/validate_layer03.sh
ros2 topic echo /humanoid/state/floating_base --once
```

The fixed-base test observed three startup estimates in degraded mode followed by **42 complete estimates** in ready mode with qualified double support. It also received `/odom` and both root transforms. Check `complete_state_valid` as well as topic availability. A degraded estimate can still produce odometry and TF while translation is unqualified.

## Chapter 03-04 contact estimation verification

`contact_state_builder_node` uses synchronized joint and pelvis IMU state and sole-frame kinematics to infer foot support. It publishes support mode, confidence, and validity on `/humanoid/state/contact` for the floating-base estimator.

Run the core and deterministic upstream checks from the built ROS workspace on an unused local ROS domain:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=91 ROS_LOCALHOST_ONLY=1 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
CONTACT_EVIDENCE="$(mktemp -d /tmp/layer-03-04-evidence.XXXXXX)"
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest -q \
  src/humanoid_contact_estimation/test/test_contact_estimator_core.py
python3 src/humanoid_contact_estimation/tools/test_deterministic_state_pipeline.py \
  --self-test --workspace "$PWD" --evidence "$CONTACT_EVIDENCE/canonical.json"
```

To verify steady double support, start the three fixed-base launches in [Chapter 03-03](#chapter-03-03-floating-base-estimator-verification), wait for contact messages, then run the live audit on that ROS domain:

```bash
python3 src/humanoid_contact_estimation/tools/mujoco_contact_runtime_audit.py \
  --require-double-support --evidence "$CONTACT_EVIDENCE/fixed-base.json"
```

The deterministic run verified source ownership, valid canonical state, approximately **20 Hz** delivery, and cleanup. The fixed-base run produced **160 valid double-support outputs**. All **143** output timestamps in the shared observation window matched an input timestamp. The audit requires enough overlapping samples and a match ratio of at least 90%.

---

# 28. IMU

Primary broadcaster:

```text
/pelvis_imu_broadcaster
```

Typical target frequency:

```text
~250 Hz
```

Typical measured value during validation:

```text
249.9 Hz
```

Dashboard endpoints:

```text
/api/imu/status
/api/imu/orientation
```

## Chapter 01-05 live IMU acceptance

On the NanoPC, confirm the physical sensor is a MicroStrain 3DM-GX5-25 and that Linux exposes the expected device alias. Check that the measured mounting orientation agrees with the transform in [the pelvis broadcaster configuration](ros2_ws/src/humanoid_imu/config/pelvis_imu_broadcaster.yaml). The current identity quaternion assumes the sensor and pelvis axes are aligned.

```bash
ls -l /dev/microstrain_main
```

Keep the sensor stationary and start the standalone IMU launch on an isolated ROS domain. The launch uses the project's [physical driver configuration](ros2_ws/src/humanoid_imu/config/microstrain_gx5_25.yaml).

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=91 ROS_LOCALHOST_ONLY=1 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
ros2 launch humanoid_imu real_gx5_25.launch.py
```

In a second terminal, source the same ROS workspace and export the same ROS settings:

```bash
ros2 topic info /pelvis_imu_broadcaster/imu
timeout 10s ros2 topic echo /pelvis_imu_broadcaster/imu sensor_msgs/msg/Imu --once --field header
timeout 10s ros2 topic echo /pelvis_imu_broadcaster/imu sensor_msgs/msg/Imu --once --field linear_acceleration
timeout 10s ros2 topic hz /pelvis_imu_broadcaster/imu
timeout 10s ros2 service call /pelvis_imu/get_status std_srvs/srv/Trigger '{}'
```

Record one publisher, frame `pelvis_link`, **225–275 Hz**, a stationary acceleration magnitude of **8.5–11.2 m/s²**, and `success: true` from the supervisor. Stop the launch with Ctrl+C. [Acceptance thresholds](ros2_ws/src/humanoid_imu/config/pelvis_imu_acceptance.yaml)

---

# 29. Intel RealSense D435i

Camera:

```text
Intel RealSense D435i
```

RGB configuration:

```text
1280 × 720
30 FPS
RGB8
```

Depth configuration:

```text
848 × 480
30 FPS
Z16
```

Launch files include:

```text
layer02_03_realsense.launch.py
layer02_03_realsense_acceptance.launch.py
```

Dashboard endpoints:

```text
/api/realsense/rgb/frame
/api/realsense/depth/frame
```

## Chapter 01-03 live camera acceptance

On the Jetson, connect the RealSense camera and check that the device can be enumerated. Record the model, serial number, firmware, and USB connection.

```bash
lsusb
source /opt/ros/humble/setup.bash
rs-enumerate-devices -s
```

With the ROS workspace already built, run the camera acceptance launch on an isolated local ROS domain. Replace the serial number placeholder and use the device type for your camera (`d435i` or `d455`).

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source install/setup.bash
export ROS_DOMAIN_ID=91 ROS_LOCALHOST_ONLY=1
ros2 launch humanoid_realsense layer02_03_realsense_acceptance.launch.py \
  serial_no:=_YOUR_CAMERA_SERIAL device_type:=d435i
```

The acceptance node checks for consecutive healthy reports from the camera supervisor. In a second Jetson terminal, source the same workspace and verify that the color, depth, and aligned-depth topics carry image frames:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source install/setup.bash
export ROS_DOMAIN_ID=91 ROS_LOCALHOST_ONLY=1
bash src/humanoid_realsense/scripts/check_realsense_device.sh
```

Record the acceptance result and stop the camera launch with Ctrl+C. The chapter passes when the Jetson identifies the expected camera and the live stream checks pass. [Driver configuration and topics](ros2_ws/src/humanoid_realsense/README.md)

---

# 30. LiDAR

LiDAR:

```text
SLAMTEC LPX-T1M4
```

Nominal range:

```text
40 m
```

Driver:

```text
sllidar_ros2
```

Primary topic:

```text
/lidar/scan
```

Typical configuration:

```yaml
udp_ip: 192.168.11.2
udp_port: 8089
frame_id: lidar_link
scan_mode: Sensitivity
```

Dashboard endpoints:

```text
/api/lidar/status
/api/lidar/scan
```

## Chapter 01-04 live LiDAR acceptance

Check the label on the physical sensor. The project's [LPX-T1M4 profile](ros2_ws/src/humanoid_lidar/config/lpx_t1_physical.yaml) expects a UDP LiDAR at `192.168.11.2:8089`. With the LiDAR powered and connected over Ethernet, check that the Jetson routes that address through the interface connected to the sensor.

```bash
ip -brief address
ip route get 192.168.11.2
```

From the built ROS workspace on the Jetson, start the physical driver and supervisor in an isolated ROS domain.

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source install/setup.bash
export ROS_DOMAIN_ID=91 ROS_LOCALHOST_ONLY=1 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
ros2 launch humanoid_lidar layer02_04_lpx_t1.launch.py
```

In a second terminal, source the same workspace and export the same ROS settings:

```bash
ros2 topic info /lidar/scan
timeout 10s ros2 topic echo /lidar/scan sensor_msgs/msg/LaserScan --once --field header
timeout 10s ros2 topic hz /lidar/scan
ros2 service call /lidar/get_status std_srvs/srv/Trigger '{}'
```

Record one publisher, frame `lidar_link`, a scan rate within the configured **15–45 Hz** range, and `success: true` from the supervisor after the configured **120-second warm-up**. Stop the launch with Ctrl+C. [Physical supervisor configuration](ros2_ws/src/humanoid_lidar/config/lidar_supervisor_physical.yaml)

## Chapter 02-04 LiDAR driver checks

The physical launch runs the `sllidar_ros2` driver for UDP scans and the `humanoid_lidar` supervisor for scan validation. The virtual launch exercises the same supervisor with generated `sensor_msgs/msg/LaserScan` messages on `/lidar/scan`.

Build and start the virtual check from the ROS workspace:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source /opt/ros/humble/setup.bash
PYTHONNOUSERSITE=1 colcon build --symlink-install --packages-up-to humanoid_lidar
source install/setup.bash
export ROS_DOMAIN_ID=91 ROS_LOCALHOST_ONLY=1 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
ros2 launch humanoid_lidar layer02_04_lidar_virtual.launch.py
```

In a second terminal with the same ROS setup, run `ros2 service call /lidar/get_status std_srvs/srv/Trigger '{}'`. The nominal fixture returns `success: true`. Stop the launch with Ctrl+C and repeat with one `fault_mode:=VALUE` argument at a time. The supervisor returned `success: false` in all four tested modes (`zero_stamp`, `wrong_frame`, `invalid_geometry`, and `nan_range`).

---

# 31. Microphone array

Hardware:

```text
Seeed ReSpeaker XVF3800 USB 4-MIC Array
```

Topics:

```text
/microphone_array/audio/asr
/microphone_array/audio/raw
/microphone_array/doa
/microphone_array/vad
```

Typical ASR rate:

```text
~50 Hz
```

Dashboard:

```text
/api/microphone/telemetry
```

## Chapter 01-06 live microphone acceptance

Connect the ReSpeaker XVF3800 to the Jetson. Confirm that it appears in the USB inventory and that ALSA lists the capture device. The [physical microphone configuration](ros2_ws/src/humanoid_microphone/config/microphone_broadcaster.yaml) expects USB ID `2886:001a` and ALSA device `hw:CARD=ReSpeaker,DEV=0`.

```bash
lsusb
arecord -l
```

From the built ROS workspace, run the standalone microphone acceptance launch on a local ROS domain. Close any other process using the same capture device first.

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=91 ROS_LOCALHOST_ONLY=1 RMW_IMPLEMENTATION=rmw_fastrtps_cpp
ros2 launch humanoid_microphone microphone_physical_acceptance.launch.py
```

Look for `LAYER 02-06 MICROPHONE ACCEPTANCE: PASS` and five consecutive healthy reports. The [supervisor](ros2_ws/src/humanoid_microphone/config/microphone_supervisor.yaml) checks the configured ROS stream contract, including 16 kHz PCM audio and a target rate of 50 frames per second. The acceptance launch shuts down after the check.

To check the live direction-of-arrival response, start `ros2 launch humanoid_microphone microphone_production.launch.py`. In another terminal with the same ROS settings, run `ros2 topic echo /microphone_array/doa` and speak from two distinct positions. Record whether the reported direction changes with the source.

---

# 32. Speaker

Playback topic:

```text
/speaker/audio/playback
```

Main nodes:

```text
/speaker_output
/speaker_supervisor
```

Dashboard supports:

- gain
- mute
- stop playback
- playback state
- device status
- PCM status

---

# 33. Battery / BMS

Typical values shown in the dashboard:

```text
battery percentage
voltage
current
temperature
state
BMS health
```

Bridge:

```text
/dashboard_bms_snapshot_bridge
```

## Chapter 03-05 power monitor verification

`power_monitor_node` reads `sensor_msgs/msg/BatteryState` from `/battery/status` and publishes `humanoid_control_msgs/msg/PowerState` on `/humanoid/state/power` and health diagnostics on `/diagnostics`. The [monitor configuration](ros2_ws/src/humanoid_power_monitor/config/power_monitor.yaml) sets a 10 Hz output rate, a one-second telemetry timeout, and the software health thresholds. A backward simulation clock jump clears the cached battery sample until new telemetry arrives.

Source the built ROS workspace in three terminals and use the same isolated ROS settings to check the monitor without physical battery hardware:

```bash
export ROS_DOMAIN_ID=91 ROS_LOCALHOST_ONLY=1 RMW_IMPLEMENTATION=rmw_fastrtps_cpp

# Terminal A
ros2 launch humanoid_power_monitor power_monitor.launch.py

# Terminal B
ros2 topic pub --rate 5 /battery/status sensor_msgs/msg/BatteryState \
  '{present: true, voltage: 49.0, current: -2.0, percentage: 0.6, temperature: 25.0, power_supply_health: 1}'

# Terminal C
ros2 topic echo /humanoid/state/power
```

The synthetic sample should report normal health and **−98 W** using voltage multiplied by signed current. Stop the publisher and check that the monitor reports stale telemetry after about one second. Restart publication and confirm normal health returns. The localhost test also verified low-energy, critical-energy, BMS fault, and invalid-input diagnostics.

---

# 34. Power controls

Physical robot controls include:

```text
E-stop button
Power button
Shutdown button
Boot lamp
```

Purpose:

```text
E-stop
└── physically removes motor power

Power button
└── switches system / battery power

Shutdown button
└── graceful computer shutdown request

Boot lamp
└── indicates robot computer ready
```

---

# 35. Futaba RC

Hardware:

```text
Futaba T6K transmitter
Futaba R7208SB receiver
```

Interface:

```text
PWM input capture
```

Shutdown channel:

```text
Channel 6
```

Pulse range:

```text
800–2200 µs
```

Publish rate:

```text
50 Hz
```

Topics:

```text
/humanoid/hardware/futaba_state
/humanoid/hardware/rc_shutdown_request
```

The RC can request graceful shutdown.

It is **not** the physical E-stop.

---

# 36. MuJoCo simulation

MuJoCo is the main dynamic simulation environment.

Model dimensions:

```text
nq = 32
nv = 31
```

The project also uses browser-side MuJoCo/WASM for dashboard visualization.

Example model:

```text
/mujoco/asimo/xmls/asimov_integration.xml
```

---

# 37. Dashboard

The dashboard is made from:

```text
React + TypeScript frontend
FastAPI backend
ROS 2 bridge nodes
```

Main pages:

```text
Overview
Motions
Joints
Calibration
Sensors
Safety
Perception
SLAM
Log
Settings
```

---

# 38. Dashboard layout

Overview layout:

```text
Row 1
├── RGB / object stream
├── Depth stream
└── Battery / BMS

Row 2
├── Distributed Health
├── NanoPC T6
└── Jetson Orin NX

Row 3
├── IMU
├── Joint status
└── LiDAR

Row 4
└── XVF3800 microphone array
```

Robot image:

```text
dashboard/frontend/robot1.png
```

Use this project image instead of a generic humanoid image.

---

# 39. Dashboard backend

Backend directory:

```text
dashboard/backend
```

Start manually:

```bash
cd ~/robot_project/humanoid_robot/dashboard/backend

python3 -m uvicorn \
  app.main:app \
  --host 0.0.0.0 \
  --port 8000
```

Dashboard URL:

```text
http://127.0.0.1:8000
```

---

# 40. Dashboard frontend

Frontend directory:

```text
dashboard/frontend
```

Build:

```bash
cd ~/robot_project/humanoid_robot/dashboard/frontend

npm run build
```

Validate:

```bash
test -f dist/index.html \
&& echo "PASS: frontend built"
```

Production runtime normally uses:

```text
FastAPI on port 8000
```

Vite port `4173` is mainly for development/preview and is not needed in the normal production dashboard runtime.

---

# 41. Important dashboard bridge nodes

Typical nodes:

```text
/dashboard_joint_state_http_forwarder
/dashboard_position_action_state_http_forwarder
/dashboard_realsense_rgb_snapshot
/dashboard_realsense_depth_snapshot
/dashboard_lidar_snapshot_bridge
/dashboard_imu_snapshot_bridge
/dashboard_microphone_snapshot_bridge
/dashboard_speaker_snapshot_bridge
/dashboard_bms_snapshot_bridge
/dashboard_nanopc_compute_snapshot_bridge
/dashboard_jetson_compute_snapshot_bridge
/dashboard_distributed_health_snapshot_bridge
/humanoid_dashboard_bridge
```

---

# 42. Dashboard API checks

Check backend:

```bash
curl -sS \
  http://127.0.0.1:8000/api/telemetry \
| python3 -m json.tool
```

Check IMU:

```bash
curl -sS \
  http://127.0.0.1:8000/api/imu/status \
| python3 -m json.tool
```

Check LiDAR:

```bash
curl -sS \
  http://127.0.0.1:8000/api/lidar/status \
| python3 -m json.tool
```

---

# 43. Duplicate ROS nodes

Do not run manual copies of nodes that are already started by bringup.

Especially important:

```text
/dashboard_position_action_client
/dashboard_position_trajectory_client
/humanoid_odom_tf_publisher
```

Check:

```bash
ros2 node list | sort
```

If ROS reports duplicate node names, inspect process ownership:

```bash
ps -eo pid,ppid,tty,lstart,cmd \
| grep -E \
'[d]ashboard_position_action_client|[d]ashboard_position_trajectory_client'
```

Preferred cleanup:

> Go to the terminal where the manual node was started and press `Ctrl+C`.

Avoid broad commands such as:

```text
pkill -f ...
```

because they can stop unrelated processes or terminals.

---

# 44. Shutdown system

Typical nodes:

```text
/shutdown_coordinator_node
/shutdown_motion_inhibit_node
/nanopc_shutdown_agent_node
/jetson_shutdown_agent_node
```

The goal is to coordinate a clean shutdown across the robot's distributed computers.

---

# 45. Docker

Main image families:

```text
humanoid/nanopc-t6
humanoid/jetson-orin-nx
humanoid/windevpc-dashboard
```

List images:

```bash
docker images
```

Save an image:

```bash
docker save \
  -o humanoid_image.tar \
  humanoid/nanopc-t6:real-arm64
```

Load an image:

```bash
docker load \
  -i humanoid_image.tar
```

---

# 46. Offline development

The project is designed to support offline robot-site installation.

Preferred workflow:

```text
Internet-connected Windows PC
        ↓
download packages
        ↓
store in offline package library
        ↓
install from local files in WSL2 / Docker
        ↓
deploy to robot
```

Main package library:

```text
D:\01.complete\00.MyProject\robot_project\02_OFFLINE_PACKAGE_LIBRARY
```

---

# 47. Offline ROS 2 packages

AMD64:

```text
D:\01.complete\00.MyProject\robot_project\
02_OFFLINE_PACKAGE_LIBRARY\
01_APT_DEB\
UBUNTU2204_AMD64_ROS2_HUMBLE\
debs
```

ARM64:

```text
D:\01.complete\00.MyProject\robot_project\
02_OFFLINE_PACKAGE_LIBRARY\
01_APT_DEB\
UBUNTU2204_ARM64_ROS2_HUMBLE\
debs
```

---

# 48. Offline Python wheels

```text
D:\01.complete\00.MyProject\robot_project\
02_OFFLINE_PACKAGE_LIBRARY\
02_PYTHON_WHEELS\
UBUNTU2204_AMD64\
PY310
```

---

# 49. Offline Node.js / NPM

Node.js:

```text
D:\01.complete\00.MyProject\robot_project\
02_OFFLINE_PACKAGE_LIBRARY\
03_NODEJS\
UBUNTU2204_AMD64
```

NPM cache:

```text
D:\01.complete\00.MyProject\robot_project\
02_OFFLINE_PACKAGE_LIBRARY\
03_NPM\
UBUNTU2204_AMD64\
humanoid_dashboard_frontend
```

---

# 50. Offline Docker images

```text
D:\01.complete\00.MyProject\robot_project\
02_OFFLINE_PACKAGE_LIBRARY\
02_DOCKER_IMAGES
```

---

# 51. Virtual machines

VirtualBox Ubuntu 22.04 VMs are used while real NanoPC and Jetson hardware are unavailable.

Typical network:

```text
192.168.142.0/24
```

Example addresses used during development:

```text
NanoPC VM : 192.168.142.250
Windows PC: 192.168.142.231
Gitea     : 192.168.142.227
```

---

# 52. Git

Remote repository:

```text
http://192.168.142.227:3000/RobotDevelopmentTeam/humanoid_robot.git
```

Check:

```bash
git remote -v
```

Typical workflow:

```bash
git status
git add .
git commit -m "describe the change"
git pull --rebase
git push
```

---

# 53. Useful ROS 2 commands

## Nodes

```bash
ros2 node list
```

## Topics

```bash
ros2 topic list
```

## Topic details

```bash
ros2 topic info \
  /dashboard_bridge/position_action/cancel \
  --verbose
```

## Node details

```bash
ros2 node info \
  /dashboard_position_action_client
```

## Controllers

```bash
ros2 control list_controllers
```

## Hardware interfaces

```bash
ros2 control list_hardware_interfaces
```

## Actions

```bash
ros2 action list
```

---

# 54. Important topics

```text
/joint_states

/humanoid/state/contact
/humanoid/state/fall
/humanoid/state/floating_base

/humanoid/safety/joint_limit_status
/humanoid/safety/position_trajectory_gate_status
/humanoid/safety/estop_status

/humanoid/control/follow_joint_trajectory

/dashboard_bridge/position_action/command
/dashboard_bridge/position_action/state
/dashboard_bridge/position_action/cancel

/dashboard_bridge/position_trajectory/command
/dashboard_bridge/position_trajectory/state
/dashboard_bridge/position_trajectory/cancel

/lidar/scan

/microphone_array/audio/asr
/microphone_array/audio/raw
/microphone_array/doa
/microphone_array/vad

/speaker/audio/playback

/humanoid/hardware/futaba_state
/humanoid/hardware/rc_shutdown_request
```

---

# 55. Important nodes

Depending on which launch file is running, the ROS graph may include:

```text
/asimov_robot_state_publisher
/bms_driver_node
/contact_state_builder_node
/controller_manager

/dashboard_bms_snapshot_bridge
/dashboard_distributed_health_snapshot_bridge
/dashboard_imu_snapshot_bridge
/dashboard_jetson_compute_snapshot_bridge
/dashboard_joint_state_http_forwarder
/dashboard_lidar_snapshot_bridge
/dashboard_microphone_snapshot_bridge
/dashboard_nanopc_compute_snapshot_bridge
/dashboard_position_action_client
/dashboard_position_action_state_http_forwarder
/dashboard_position_trajectory_client
/dashboard_realsense_depth_snapshot
/dashboard_realsense_rgb_snapshot
/dashboard_speaker_snapshot_bridge
/dashboard_thermal_status_snapshot_bridge

/fall_state_detector_node

/humanoid_dashboard_bridge
/humanoid_floating_base_estimator
/humanoid_odom_tf_publisher
/humanoid_odometry_publisher
/humanoid_pelvis_tf_publisher
/humanoid_pipeline_watchdog
/humanoid_state_aggregator
/humanoid_state_input_router
/humanoid_state_to_joint_state

/jetson_shutdown_agent_node
/joint_limit_checker_node
/joint_state_broadcaster
/mujoco_control_description_publisher
/mujoco_ros2_control_node
/nanopc_shutdown_agent_node
/pelvis_imu_broadcaster
/position_trajectory_controller
/position_trajectory_safety_gate_node
/power_monitor_node
/shutdown_coordinator_node
/shutdown_motion_inhibit_node
/thermal_safety_node
```

---

# 56. Validation checklist before motion

Before moving the robot:

- confirm controller is active
- confirm joint-limit checker is OK
- confirm measured joint positions are valid
- confirm all 23 command joints are present
- confirm joint order is correct
- confirm there are no duplicate action clients
- confirm there are no duplicate trajectory clients
- confirm current pose is used as motion start
- confirm STOP works
- use a small safe pose first
- keep the physical E-stop accessible

---

# 57. Recommended motion test order

Use this order when validating new motion code:

```text
1. No-motion communication test
2. STOP with no active goal
3. Tiny single pose
4. Slow single pose
5. STOP during active pose
6. Two-pose action
7. Multi-pose action
8. Bumpless first-pose transition
9. Standing motion
10. Walking preparation
11. Walking sequence
```

Do not start with a walking test after changing motion-control code.

---

# 58. Current development priorities

Current work includes:

- reliable action STOP
- end-to-end cancellation validation
- duplicate-node cleanup
- motion-start latency analysis
- bumpless first-pose transition
- dashboard execution-state synchronization
- real ENCOS hardware qualification
- NanoPC deployment
- Jetson deployment
- sensor integration
- SLAM integration
- perception integration
- distributed health monitoring

---

# 59. Known issue: action startup delay

If a motion takes a long time to start, inspect:

```text
Dashboard button
    ↓
FastAPI
    ↓
ros2 topic publication
    ↓
DDS discovery
    ↓
position_action_client
    ↓
position_trajectory_client
    ↓
FollowJointTrajectory goal
    ↓
controller
```

The internal action pose handoff delay is only:

```text
0.10 s
```

So a multi-second delay is likely caused somewhere else in the chain.

A future improvement is to replace short-lived `ros2 topic pub --once` subprocess calls with persistent ROS publishers where appropriate.

---

# 60. Known issue: large first motion

If the robot suddenly moves a large distance when an action starts, the most likely reason is:

```text
current robot pose != first saved pose
```

Preferred behavior:

```text
q_actual
   ↓
smooth limited transition
   ↓
first saved action pose
```

---

# 61. Project design rules

The most important architectural rules are:

1. Use ROS 2 DDS for robot communication.
2. Use JointTrajectoryController for production position control.
3. Use 23 command joints.
4. Start motion from measured state.
5. Keep the physical E-stop independent of ROS.
6. Use joint-limit status for software trajectory authorization.
7. Keep thermal monitoring separate from motor authorization.
8. Keep fall detection observation-only.
9. Treat the dashboard as an engineering interface, not the physical safety authority.
10. Keep the system deployable offline.
11. Test in simulation before real hardware where practical.
12. Avoid duplicate ROS nodes.

---

# 62. Project goal

The final goal is a full humanoid robotics platform where the same software architecture can move smoothly from:

```text
development
    ↓
simulation
    ↓
virtual target computers
    ↓
real NanoPC / Jetson
    ↓
real ENCOS motors
    ↓
full robot operation
```

The project is intended to combine:

```text
23-joint position control
ENCOS servo hardware
state estimation
balance
vision
depth sensing
LiDAR
SLAM
speech
audio
perception
human interaction
distributed computing
hardware power management
physical safety
web-based engineering tools
offline deployment
```

while keeping the control system understandable, testable, and maintainable.

---

# 63. Quick reference

## Workspace

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
```

## Environment

```bash
source /opt/ros/humble/setup.bash
source ~/robot_project/humanoid_robot/ros2_ws/install/setup.bash

export ROS_DOMAIN_ID=20
export ROS_LOCALHOST_ONLY=0
```

## Build

```bash
colcon build --symlink-install
```

## Dashboard

```text
http://127.0.0.1:8002
```

## Nodes

```bash
ros2 node list
```

## Topics

```bash
ros2 topic list
```

## Controllers

```bash
ros2 control list_controllers
```

## Hardware interfaces

```bash
ros2 control list_hardware_interfaces
```

## Cancel a position action

```bash
curl -sS \
  -X POST \
  http://127.0.0.1:8000/api/motions/position/cancel-action \
  -H 'Content-Type: application/json' \
  -d '{"request_id":"manual-stop"}'
```

---

# 64. Repository

Git server:

```text
http://192.168.142.227:3000/RobotDevelopmentTeam/humanoid_robot.git
```

---

# 65. Maintainer

```text
Humanoid Robot Development Team
```

---

## Final note

This project is still evolving. Some nodes, topics, endpoints, and target-computer responsibilities may change as real hardware replaces simulation and virtual machines.

When changing control, motion, or safety-related code:

> validate the communication path first, use a small motion second, and only then move to larger robot behaviors.
