
# Terminal 1

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_mujoco \
  asimov_mujoco_position_runtime.launch.py
```

# Terminal 2

```bash
cd /home/member1/robot_project/humanoid_robot/ros2_ws
source /opt/ros/humble/setup.bash
source install/setup.bash

echo "=== BEFORE ==="
ros2 control list_controllers -c /controller_manager

echo
echo "=== ACTIVATE POSITION CONTROLLER ==="
ros2 control set_controller_state \
  position_trajectory_controller \
  active \
  -c /controller_manager

echo
echo "=== AFTER ==="
ros2 control list_controllers -c /controller_manager

echo
echo "=== ACTION ENDPOINT ==="
ros2 action info \
  /position_trajectory_controller/follow_joint_trajectory
```
# terminal 3

```bash
cd /home/member1/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_state_estimation \
  asimov_complete_layer03_pipeline.launch.py \
  input_profile:=mujoco \
  use_sim_time:=true
```
# terminal 4

```bash
cd /home/member1/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_contact_estimation \
  contact_state_builder.launch.py \
  use_sim_time:=true
```

# terminal 5

```bash
cd /home/member1/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_fall_detection \
  fall_state_detector.launch.py \
  use_sim_time:=true
```

# terminal 6 

## Use fake safety source

```bash
cd /home/member1/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_safety \
  asimov_simulation_fake_safety_sources.launch.py \
  use_sim_time:=true \
  thermal_scenario:=normal \
  estop_scenario:=clear
```

# terminal 7 

## common safety processors

```bash
cd /home/member1/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_safety \
  asimov_common_safety_processors.launch.py \
  use_sim_time:=true \
  safety_profile:=simulation \
  estop_state_topic:=/test/estop/state
```

# terminal 8

## Joint Limite checker

```bash
cd /home/member1/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_safety \
  joint_limit_checker_passive.launch.py \
  use_sim_time:=true
```














# Terminal 1
```bash
cd ~/robot_project/humanoid_robot/dashboard/backend

/usr/bin/python3 -m uvicorn \
  app.main:app \
  --host 127.0.0.1 \
  --port 8000
```

# Terminal 2

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch \
  humanoid_mujoco \
  asimov_mujoco_position_runtime.launch.py
```
# terminal 3

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

echo "============================================================"
echo "TERMINAL 3 — DASHBOARD JOINT STATE HTTP FORWARDER"
echo "============================================================"

ros2 run \
  humanoid_dashboard_bridge \
  dashboard_joint_state_http_forwarder
```

# Terminal 4

```bash
ros2 control set_controller_state \
  position_trajectory_controller \
  active
```

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

echo "============================================================"
echo "05-05.12 — TERMINAL 2 — LAYER 03 STATE PIPELINE"
echo "============================================================"

ros2 launch \
  humanoid_state_estimation \
  asimov_complete_layer03_pipeline.launch.py \
  input_profile:=mujoco \
  use_sim_time:=true
```

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

echo "============================================================"
echo "05-05.12 — TERMINAL 3 — CONTACT ESTIMATION"
echo "============================================================"

ros2 launch \
  humanoid_contact_estimation \
  contact_state_builder.launch.py \
  use_sim_time:=true
```

```bash
cd ~/robot_project/humanoid_robot/ros2_ws

source /opt/ros/humble/setup.bash
source install/setup.bash

echo "============================================================"
echo "05-05.12 — TERMINAL 4 — COMPUTATION-ONLY WBC"
echo "============================================================"

ros2 launch \
  humanoid_control \
  humanoid_wbc_mujoco_standing_validation.launch.py
```