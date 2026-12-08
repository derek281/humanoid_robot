# encos_driver — Robot1 ENCOS V1.19 hardware backend

This ROS 2 Humble package connects Robot1's ENCOS actuators to ROS through SocketCAN. It provides the motor driver for course Chapter 02-01 and supports the physical actuators covered in Chapter 01-01.

## Robot1 position-control runtime

`runtime/nanopc_actual_can.sh` launches [encos_nanopc_full23_can.launch.py](launch/encos_nanopc_full23_can.launch.py). The launch starts `ros2_control_node`, which runs as `/controller_manager` and loads the `encos_driver/EncosSystemInterface` hardware plugin.

```text
position_trajectory_controller
    → EncosSystemInterface
    → SocketCAN can0 and can1
    → 23 ENCOS motors

ENCOS feedback
    → EncosSystemInterface
    → joint_state_broadcaster
    → /joint_states and /dynamic_joint_states
```

The controller commands position for 23 joints. The broadcaster configuration adds two state-only wrist joints. The hardware plugin exposes position, velocity, current, raw feedback, temperature, communication status, and fault information.

| Configuration | Purpose |
| --- | --- |
| [Full-23 URDF](config/encos_nanopc_full23.urdf) | Selects the hardware plugin, calibration file, and command and state interfaces |
| [Active motor map](include/encos_driver/encos_motor_map.hpp) | Defines the joint-to-(bus, motor ID) mapping, with 12 motors on `can0` and 11 on `can1` |
| [Calibration file](../../../data/calibration/encos_calibration.yaml) | Stores the joint calibration records. The hardware plugin loads direction and position offset from this file |
| [Controller configuration](config/encos_nanopc_full23_controllers.yaml) and [trajectory parameters](config/encos_nanopc_full23_jtc.yaml) | Define the joint-state broadcaster and position trajectory controller |

An actuator address consists of its **bus and motor ID**. The same numeric ID can appear on both buses. Robot1 uses Classic CAN at **1 Mbit/s**.

If the CAN backend fails to start, the hardware plugin can leave `/controller_manager` active in offline mode with invalid feedback and motor output inhibited. A visible controller manager alone cannot verify motor connectivity. On a running installation, inspect controller state and check the per-joint `communication_online` and `feedback_fresh` fields in `/dynamic_joint_states`.

## Build and test

Run from a Bash terminal on a ROS 2 Humble host:

```bash
cd ~/robot_project/humanoid_robot/ros2_ws
source /opt/ros/humble/setup.bash
PYTHONNOUSERSITE=1 colcon build --symlink-install --packages-up-to encos_driver
source install/setup.bash
colcon test --packages-select encos_driver
colcon test-result --test-result-base build/encos_driver --verbose
```

The registered protocol suite covers eight ENCOS V1.19 cases and runs without motor hardware.

## Runtime entry points

Use the project scripts from the repository root. Choose one runtime per ROS domain.

| Script | Purpose |
| --- | --- |
| [`runtime/nanopc_actual_vcan.sh`](../../../runtime/nanopc_actual_vcan.sh) | Runs the virtual ENCOS fixture on `vcan0` and `vcan1` |
| [`runtime/nanopc_actual_can.sh`](../../../runtime/nanopc_actual_can.sh) | Starts the Robot1 runtime on the physical NanoPC with its SocketCAN interfaces |
| [`runtime/nanopc_cleanup.sh`](../../../runtime/nanopc_cleanup.sh) | Stops the NanoPC runtime |

With either runtime already running, source the workspace and use ROS domain 20 to inspect it:

```bash
source ~/robot_project/humanoid_robot/ros2_ws/install/setup.bash
export ROS_DOMAIN_ID=20
ros2 control list_controllers
ros2 topic echo /joint_states --once
ros2 topic echo /dynamic_joint_states --once
```

## Standalone lifecycle driver

[`encos_driver.launch.py`](launch/encos_driver.launch.py) starts the separate `/encos_driver_node` lifecycle executable for the topic-based impedance path. Its default parameters come from [robot1_2usbcan.yaml](config/robot1_2usbcan.yaml). The [single-adapter commissioning profile](config/robot1_single_usbcan_50hz.yaml) configures 50 Hz control, 25 Hz state publication, and a 250 µs transmit gap. These profiles configure the standalone node. The full-23 position runtime uses the hardware plugin configuration above.

The node subscribes to `/humanoid/control/joint_impedance_safe` and publishes `/joint/state`, `/encos/actuator_states`, `/encos/driver_state`, `/encos/can_bus_states`, `/encos/fault_events`, and `/diagnostics`.

Its maintenance services are `/encos/query_actuator`, `/encos/recover_faults`, `/encos/set_zero`, `/encos/set_can_id`, and `/encos/set_communication_mode`. The supplied standalone physical profiles leave `limits_verified` and `torque_constants_verified` false. The motion and maintenance checks use the node's own configuration and actuator state.
