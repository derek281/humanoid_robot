# Layer 03-02 — Full Node Source Bundle

**Project:** ASIMOV v1 humanoid robot  
**Prepared:** 2026-08-04  
**Layer:** 03-02 — Robot State Publisher and TF Architecture  
**Status represented:** `LAYER_03_02_TF_ACCEPTED`

## Important scope statement

This archive contains the complete source package developed for Layer 03-02:

- `humanoid_state_to_joint_state`
- deterministic adapter validation
- integrated validated-state-to-TF launch
- end-to-end TF validation
- live MuJoCo-to-TF validation
- final Layer 03-02 closure audit

Layer 03-03 implementation source is **not** included because Layer 03-03 had not yet been implemented at this closure point. Only the ownership boundary was defined:

```text
Layer 03-02 owns:
  pelvis_link -> articulated body links

Layer 03-03 will own:
  odom -> base_footprint -> pelvis_link

SLAM/localization owns:
  map -> odom
```

## Production runtime path

```text
/humanoid/state/synchronized
  -> /humanoid_state_to_joint_state
  -> /humanoid/state/joint_states_validated
  -> /asimov_robot_state_publisher
  -> /tf + /tf_static + /robot_description
```

## Required existing project dependencies

This package expects these project packages/files to already exist in the workspace:

- `humanoid_control_msgs/msg/HumanoidState`
- `humanoid_description/config/asimov_urdf_joint_frame_contract.json`
- `humanoid_description/urdf/asimov/asimov.urdf.xacro`

Snapshots of the accepted message and joint-contract interfaces are included under `supporting_contract_snapshot/` for checking. They are references, not automatic replacements for the user's current project files.

## Accepted parameters

```text
input_topic: /humanoid/state/synchronized
output_topic: /humanoid/state/joint_states_validated
expected_frame_id: pelvis_link
max_transport_age_sec: 0.150
max_source_joint_age_sec: 0.100
max_source_skew_sec: 0.020
future_tolerance_sec: 0.050
position_limit_tolerance_rad: 0.005
```

## Build

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source /opt/ros/humble/setup.bash
colcon build --packages-select humanoid_state_processing --symlink-install
source install/setup.bash
```

## Launch

System clock:

```bash
ros2 launch humanoid_state_processing asimov_validated_tf_pipeline.launch.py use_sim_time:=false
```

MuJoCo simulation clock:

```bash
ros2 launch humanoid_state_processing asimov_validated_tf_pipeline.launch.py use_sim_time:=true
```

## Primary executable

```bash
ros2 run humanoid_state_processing humanoid_state_to_joint_state
```

## Final closure audit

```bash
python3 src/humanoid_state_processing/tools/finalize_layer_03_02_tf.py
```
