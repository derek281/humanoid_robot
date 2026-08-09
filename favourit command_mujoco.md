```bash
ros2 service call \
  /mujoco_ros2_control_node/reset_world \
  mujoco_ros2_control_msgs/srv/ResetWorld \
  "{}"
```

```bash
ros2 service call \
  /mujoco_ros2_control_node/set_pause \
  mujoco_ros2_control_msgs/srv/SetPause \
  "{paused: false}"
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