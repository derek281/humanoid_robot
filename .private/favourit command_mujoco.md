```bash
ros2 service call \
  /mujoco_ros2_control_node/reset_world \
  mujoco_ros2_control_msgs/srv/ResetWorld \
  "{keyframe: standing}"

ros2 control switch_controllers \
  --activate safe_effort_controller \
  --strict

  ros2 control switch_controllers \
  --deactivate safe_effort_controller \
  --strict

  ros2 service call \
  /mujoco_ros2_control_node/step_simulation \
  mujoco_ros2_control_msgs/srv/StepSimulation \
  "{steps: 1}"

  ros2 service call \
  /mujoco_ros2_control_node/set_pause \
  mujoco_ros2_control_msgs/srv/SetPause \
  "{paused: true}"
```

```bash
ros2 control list_controllers
ros2 control list_hardware_interfaces
```

ros2 control switch_controllers \
  --activate safe_effort_controller \
  --strict

  ros2 control switch_controllers \
  --deactivate safe_effort_controller \
  --strict

```bash

```

```bash
ros2 control switch_controllers \
  --activate safe_effort_controller \
  --strict
```


 ros2 control switch_controllers \
  --deactivate safe_effort_controller \
  > /tmp/asimov_active_switch.txt \
  2>&1 &

ros2 service call \
  /mujoco_ros2_control_node/set_pause \
  mujoco_ros2_control_msgs/srv/SetPause \
  "{paused: false}"

  sleep 0.10

  ros2 service call \
  /mujoco_ros2_control_node/set_pause \
  mujoco_ros2_control_msgs/srv/SetPause \
  "{paused: true}"

  ros2 control list_controllers