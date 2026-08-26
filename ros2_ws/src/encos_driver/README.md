# encos_driver — Robot1 ENCOS V1.19 Hardware Backend

This ROS 2 Humble package is the physical ENCOS backend for Robot1.

## Production data path

```text
/humanoid/control/joint_impedance_safe
  humanoid_control_msgs/msg/JointImpedanceCommand
                    |
                    v
             encos_driver_node
                    |
       ENCOS hybrid CAN frames
                    |
                 can0
                    |
              23 ENCOS motors
                    |
             CAN feedback
                    |
             encos_driver_node
                    |
                    v
/joint/state
  sensor_msgs/msg/JointState
```

The hardware path does **not** use `mujoco_joint_impedance_servo_node`. ENCOS force-position hybrid mode already carries Kp, Kd, target position, target speed, and feed-forward torque; the ENCOS drive closes that embedded loop.

## Production topics

Subscribes:

- `/humanoid/control/joint_impedance_safe`

Publishes:

- `/joint/state` — all configured Robot1 joints
- `/encos/actuator_states`
- `/encos/driver_state`
- `/encos/can_bus_states`
- `/encos/fault_events`
- `/diagnostics`

## Maintenance services

- `/encos/query_actuator`
- `/encos/recover_faults`
- `/encos/set_zero`
- `/encos/set_can_id`
- `/encos/set_communication_mode`

Maintenance changes require the configured motors to be disabled; zero/ID/mode writes are guarded and the core applies the ENCOS >500 ms post-setting quiet interval.

## USB-CAN profile

Use Classic CAN at **1 Mbit/s**. Reduce the application update rate, not the physical CAN bitrate.

The supplied all-23-on-one-adapter commissioning profile is:

```text
control_rate_hz:       50
state_publish_rate_hz: 25
tx_inter_frame_gap_us: 250
```

Use `config/robot1_single_usbcan_50hz.yaml` first. This is a slow commissioning profile, not a final dynamic-walking transport design.

## Motion is blocked by default

The real Robot1 YAML files ship with:

```yaml
limits_verified: false
torque_constants_verified: false
```

Before physical motion, enter the exact ENCOS model/ranges for each actuator plus direction, zero, joint limits, torque/current limits, and torque constant.

## Build

```bash
source /opt/ros/humble/setup.bash
cd ~/robot_project/humanoid_robot/ros2_ws
colcon build --symlink-install --packages-up-to encos_driver
source install/setup.bash
```

Check the existing Robot1 command schema before build/testing:

```bash
ros2 interface show humanoid_control_msgs/msg/JointImpedanceCommand
```

The adapter header `include/encos_driver/robot1_impedance_adapter.hpp` supports the field aliases documented in the top-level README.

## Start

```bash
sudo ~/robot_project/humanoid_robot/ros2_ws/src/encos_driver/tools/setup_socketcan_usb.sh can0

ros2 launch encos_driver encos_driver.launch.py \
  params_file:=~/robot_project/humanoid_robot/ros2_ws/src/encos_driver/config/robot1_single_usbcan_50hz.yaml

ros2 lifecycle set /encos_driver_node configure
ros2 lifecycle set /encos_driver_node activate
```

Then inspect:

```bash
ros2 topic echo /joint/state --once
ros2 topic echo /encos/driver_state --once
ros2 topic echo /diagnostics --once
```
