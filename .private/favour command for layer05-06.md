###  01 run mujoco
```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source ~/robot_project/humanoid_robot/.venv_mujoco/bin/activate
source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch humanoid_mujoco \
  asimov_mujoco_canonical_runtime.launch.py \
  headless:=true
  
```

```bash
ros2 run controller_manager spawner \
  safe_effort_controller \
  -c /controller_manager \
  -p src/humanoid_mujoco/config/safe_effort_controller.yaml \
  --stopped
```

### 02 layer 3 aggregator and humanoid estimation

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

deactivate 2>/dev/null || true
source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_state_estimation \
  asimov_complete_layer03_pipeline.launch.py \
  input_profile:=mujoco \
  use_sim_time:=true
```
### 03 huamnoid contact estimation

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 run \
  humanoid_contact_estimation \
  contact_state_builder_node \
  --ros-args \
  --params-file \
  src/humanoid_contact_estimation/config/contact_state_builder_mujoco_calibrated.yaml \
  -p use_sim_time:=true
```

### 04  kinematic_com_estimator_node

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

deactivate 2>/dev/null || true
source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 run \
  humanoid_control \
  kinematic_com_estimator_node \
  --ros-args \
  --params-file \
  src/humanoid_control/config/asimov_v1_kinematic_com_estimator.yaml \
  -p use_sim_time:=true
```

### 05 odom_com_fusion_node

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

deactivate 2>/dev/null || true
source /opt/ros/humble/setup.bash
source install/setup.bash

CONFIG="$(
  ros2 pkg prefix humanoid_control
)/share/humanoid_control/config/asimov_v1_odom_com_fusion.yaml"

ros2 run \
  humanoid_control \
  odom_com_fusion_node \
  --ros-args \
  --params-file "$CONFIG"
```
### 06 support polygon

``` bash
cd ~/robot_project/humanoid_robot/ros2_ws


source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 run \
  humanoid_control \
  support_polygon_estimator \
  --ros-args \
  --params-file \
  src/humanoid_control/config/support_polygon_estimator.yaml \
  -p use_sim_time:=true
```

### 07 Terminal 8 safety_sources

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_safety \
  asimov_simulation_fake_safety_sources.launch.py \
  use_sim_time:=true
```

### 08 safety_processors

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_safety \
  asimov_common_safety_processors.launch.py \
  use_sim_time:=true \
  safety_profile:=simulation \
  estop_state_topic:=/test/estop/state
```

### 09   joint_limit

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_safety \
  joint_limit_checker_passive.launch.py \
  use_sim_time:=true
```

### 10 effort_limit

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_safety \
  effort_limit_checker_passive.launch.py \
  use_sim_time:=true \
  safety_profile:=simulation
```

### 11 fall_state_detector

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_fall_detection \
  fall_state_detector.launch.py \
  use_sim_time:=true
```

### 12 command_safety_gate_node

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source /home/member1/robot_project/humanoid_robot/.venv_mujoco/bin/activate
source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 run \
  humanoid_safety \
  command_safety_gate_node \
  --ros-args \
  --params-file \
  src/humanoid_safety/config/command_safety_gate.yaml
```

### 13 mujoco_joint_impedance_servo_node


```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source /home/member1/robot_project/humanoid_robot/.venv_mujoco/bin/activate
source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 run \
  humanoid_mujoco \
  mujoco_joint_impedance_servo_node \
  --ros-args \
  --params-file \
  src/humanoid_mujoco/config/asimov_mujoco_impedance_servo.yaml
```

### Terminal 15

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 run \
  humanoid_control \
  single_joint_impedance_test_node \
  --ros-args \
  -p use_sim_time:=true \
  -p target_joint:=left_elbow_joint \
  -p armed:=false \
  -p target_offset_rad:=0.0 \
  -p kp:=20.0 \
  -p kd:=2.0
```




### Start the Layer-04 command safety gate

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_safety \
  command_safety_gate_passive.launch.py \
  use_sim_time:=true
```

### impedance servo node

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 run \
  humanoid_mujoco \
  mujoco_joint_impedance_servo_node \
  --ros-args \
  --params-file \
  "$(ros2 pkg prefix humanoid_mujoco)/share/humanoid_mujoco/config/asimov_mujoco_impedance_servo.yaml"
```

### fall detector

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_fall_detection \
  fall_state_detector.launch.py \
  use_sim_time:=true
```
  ### layer 05 stand pose node

```bash
  cd ~/robot_project/humanoid_robot/ros2_ws

  source /opt/ros/humble/setup.bash
  source install/setup.bash

  ros2 run \
    humanoid_control \
    stand_pose_node
    --ros-args \
    -p use_sim_time:=true

ros2 run humanoid_control stand_pose_node \
  --ros-args \
  -p use_sim_time:=true \
  -r /humanoid/control/joint_impedance_candidate:=/humanoid/control/joint_impedance_safe
```

```bash
ros2 service call \
  /humanoid/safety/set_force_command_authorization \
  std_srvs/srv/SetBool \
  "{data: true}"
```


```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source /home/member1/robot_project/humanoid_robot/.venv_mujoco/bin/activate
source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 run \
  humanoid_control \
  dual_elbow_impedance_test_node \
  --ros-args \
  -p use_sim_time:=true
```

```bash
ros2 service call \
  /simulation_startup_posture_hold/arm_capture_on_next_state \
  std_srvs/srv/Trigger \
  "{}"
```
ros2 run \
  humanoid_control \
  stand_pose_node \
  --ros-args \
  -p use_sim_time:=true

### layer05-06-01

```bash 
  ros2 run \
  humanoid_control \
  standing_ankle_balance_node \
  --ros-args \
  --params-file \
  src/humanoid_control/config/standing_ankle_balance.yaml
```

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

python3 \
  src/humanoid_mujoco/tools/simulation_startup_posture_hold.py \
  > /tmp/simulation_startup_posture_hold.log 2>&1 &
```

```text
left_hip_pitch_joint qpos index 7 value 0.0
left_hip_roll_joint qpos index 8 value 0.0
left_hip_yaw_joint qpos index 9 value 0.0
left_knee_joint qpos index 10 value 0.1
left_ankle_pitch_joint qpos index 11 value -0.05
left_ankle_roll_joint qpos index 12 value 0.0
left_toe_joint qpos index 13 value 0.0
right_hip_pitch_joint qpos index 14 value 0.05
right_hip_roll_joint qpos index 15 value 0.0
right_hip_yaw_joint qpos index 16 value 0.0
right_knee_joint qpos index 17 value -0.1
right_ankle_pitch_joint qpos index 18 value 0.05
right_ankle_roll_joint qpos index 19 value 0.0
right_toe_joint qpos index 20 value 0.0
waist_yaw_joint qpos index 21 value 0.0
neck_yaw_joint qpos index 22 value 0.0
neck_pitch_joint qpos index 23 value 0.0
right_shoulder_pitch_joint qpos index 24 value 0.0
right_shoulder_roll_joint qpos index 25 value 0.1
right_shoulder_yaw_joint qpos index 26 value 0.0
right_elbow_joint qpos index 27 value -0.785398
right_wrist_yaw_joint qpos index 28 value 0.0
left_shoulder_pitch_joint qpos index 29 value 0.0
left_shoulder_roll_joint qpos index 30 value -0.1
left_shoulder_yaw_joint qpos index 31 value 0.0
left_elbow_joint qpos index 32 value 0.785398
left_wrist_yaw_joint qpos index 33 value 0.0
```

### Joint effort

```bash
source install/setup.bash

python3 src/humanoid_mujoco/tools/joint_initial_effort_audit.py
```

