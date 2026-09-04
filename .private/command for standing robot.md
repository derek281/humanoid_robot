```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash
```


## ASIMOV STATIC STANDING BOOTSTRAP

```bash

ros2 service call \
  /mujoco_ros2_control_node/set_pause \
  mujoco_ros2_control_msgs/srv/SetPause \
  "{paused: true}"

ros2 service call \
  /humanoid/safety/set_command_authorization \
  std_srvs/srv/SetBool \
  "{data: false}"
```



### RESET MUJOCO TO CANONICAL INITIAL POSE

```bash
ros2 service call \
  /mujoco_ros2_control_node/reset_world \
  mujoco_ros2_control_msgs/srv/ResetWorld \
  "{}"
```

### 6. RESET CONTACT ESTIMATOR HISTORY 

```bash
ros2 service call \
  /contact_state_builder_node/reset \
  std_srvs/srv/Trigger \
  "{}"
```

### VERIFY ACTUATOR BACKEND 

```bash
ros2 node list | \
grep -E '^/mujoco_joint_impedance_servo_node$'

ros2 control list_controllers | \
grep -E 'safe_effort_controller|joint_state_broadcaster|pelvis_imu_broadcaster'
```

8. CHECK FINAL EFFORT OWNERSHIP 

```bash
ros2 topic info \
  /safe_effort_controller/commands \
  -v
```

## Terminal 2 — start the constant standing reference

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 run humanoid_control \
  stand_pose_node \
  --ros-args \
  -p use_sim_time:=false \
  -r /humanoid/mujoco/joint_impedance_command:=/humanoid/control/joint_impedance_safe
```