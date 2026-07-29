# Layer 00-06 Closure Audit A01

Generated UTC: `2026-07-28T12:29:47.238512+00:00`

| Check | Title | Status | Evidence |
|---|---|---:|---|
| M01 | Model identity and fixture separation | **PASS** | Direct current-source and installed-package revalidation passed |
| M02 | Canonical model inventory | **PASS** | Accepted marker found in /home/member1/robot_project/humanoid_robot/ros2_ws/audit/layer_00_06/m02_m05_report.log |
| M03 | ROS 2 to MJCF joint and actuator mapping | **PASS** | Accepted marker found in /home/member1/robot_project/humanoid_robot/ros2_ws/audit/layer_00_06/m02_m05_report.log |
| M04 | Direct MuJoCo state inspection | **PASS** | Accepted marker found in /home/member1/robot_project/humanoid_robot/ros2_ws/audit/layer_00_06/m02_m05_report.log |
| M05 | Floating-base gravity and passive physics | **PASS** | Accepted marker found in /home/member1/robot_project/humanoid_robot/ros2_ws/audit/layer_00_06/m02_m05_report.log |
| M06 | Reset, pause, resume and deterministic stepping | **PASS** | Accepted marker found in /home/member1/robot_project/humanoid_robot/ros2_ws/audit/layer_00_06/m06_lifecycle_report.log |
| M07 | ROS 2 runtime startup and graph uniqueness | **PASS** | Accepted marker found in /home/member1/robot_project/humanoid_robot/ros2_ws/audit/layer_00_06/m07_final_report.log |
| M08 | ros2_control interface inventory | **PASS** | Accepted marker found in /home/member1/robot_project/humanoid_robot/ros2_ws/audit/layer_00_06/m08_interface_inventory_report.log |
| M09 | Simulation-clock contract | **PASS** | Accepted marker found in /home/member1/robot_project/humanoid_robot/ros2_ws/audit/layer_00_06/m09_simulation_clock_report.log |
| M10 | Canonical 25-joint JointState | **PASS** | Accepted marker found in /home/member1/robot_project/humanoid_robot/ros2_ws/audit/layer_00_06/m10_joint_state_report.log |
| M11 | Pelvis IMU contract | **PASS** | Accepted marker found in /home/member1/robot_project/humanoid_robot/ros2_ws/audit/layer_00_06/m11_pelvis_imu_report.log |
| L00-06-C01 | Clean shutdown and restart repeatability | **NOT_RUN** | Report is missing: /home/member1/robot_project/humanoid_robot/ros2_ws/audit/layer_00_06/c01_shutdown_restart_report.log |
| L00-06-C02 | Source, install and package consistency | **NOT_RUN** | Report is missing: /home/member1/robot_project/humanoid_robot/ros2_ws/audit/layer_00_06/c02_source_install_consistency_report.log |
| L00-06-C03 | Final Layer 00-06 acceptance report | **NOT_RUN** | Report is missing: /home/member1/robot_project/humanoid_robot/ros2_ws/audit/layer_00_06/c03_final_acceptance_report.log |

## Overall result

**STOP: Layer 00-06 is not formally closed.**

## Scope migrations

- `legacy_M12` — **MOVED_TO_LAYER_03-01**: Production-equivalent synchronized-state boundary. humanoid_state_aggregator is the Layer 03-01 state-aggregation boundary.
- `legacy_M13` — **REMOVED_DUPLICATE_OF_M06**: Runtime reset, pause and step services. M06 already verifies reset, pause, resume and deterministic stepping.
- `legacy_M14` — **RENAMED_TO_L00-06-C01**: Clean shutdown and restart repeatability. Layer closure check, not a course M-number check.
- `legacy_M15` — **RENAMED_TO_L00-06-C02**: Source, install and package consistency. Layer closure check, not a course M-number check.
- `legacy_M16` — **RENAMED_TO_L00-06-C03**: Final Layer 00-06 acceptance report. Final administrative closure check.

## First unresolved check

`L00-06-C01 — Clean shutdown and restart repeatability`

Report is missing: /home/member1/robot_project/humanoid_robot/ros2_ws/audit/layer_00_06/c01_shutdown_restart_report.log
