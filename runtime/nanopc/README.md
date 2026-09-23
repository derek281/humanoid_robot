# NanoPC T6 shell runtime profiles

This bundle replaces the NanoPC top-level `humanoid_bringup/nanopc_t6.launch.py`
entry point with explicit shell profiles.

## Profiles

### 1. MuJoCo

```bash
./runtime/nanopc/nanopc_mujoco.sh
```

Starts:

```text
humanoid_mujoco/asimov_mujoco_position_runtime.launch.py
```

This is the simulation profile.

### 2. Actual architecture + VCAN transport

```bash
./runtime/nanopc/nanopc_actual_vcan.sh
```

Starts:

```text
EncosSystemInterface
  bus0 = vcan0
  bus1 = vcan1
```

By default the script starts `encos_vcan_23_sim.launch.py` only when no existing
23-motor VCAN simulator is detected.

To prevent auto-starting the simulator:

```bash
START_VCAN_SIM=0 ./runtime/nanopc/nanopc_actual_vcan.sh
```

### 3. Actual architecture + physical CAN

Physical CAN requires an explicit operator opt-in:

```bash
HUMANOID_ALLOW_PHYSICAL_CAN=1 \
./runtime/nanopc/nanopc_actual_can.sh
```

The script requires both `can0` and `can1` to already exist and be UP. It does
not configure the physical CAN bitrate.

## Common environment

Default:

```text
ROS 2       = Humble
ROS_DOMAIN_ID = 20
ROS_LOCALHOST_ONLY = 0
workspace   = ~/robot_project/humanoid_robot/ros2_ws
```

Override examples:

```bash
ROS_DOMAIN_ID=123 ./runtime/nanopc/nanopc_actual_vcan.sh
```

```bash
HUMANOID_PROJECT_ROOT=/opt/humanoid_robot \
./runtime/nanopc/nanopc_actual_can.sh
```

## Process ownership

The scripts do not use broad `pkill -f` or `killall` commands.

Each profile records only the PIDs that it starts. `Ctrl+C` asks only those
processes to stop.

## Static validation

```bash
./runtime/nanopc/validate_nanopc_runtime_profiles.sh
```

This performs syntax and architecture checks only. It starts no ROS node and
sends no CAN command.

## Architecture

```text
NanoPC T6
|
+-- nanopc_mujoco.sh
|     +-- MuJoCo
|     +-- ros2_control
|     +-- JointTrajectoryController
|
+-- nanopc_actual_vcan.sh
|     +-- EncosSystemInterface
|     +-- DriverCore
|     +-- vcan0 / vcan1
|     +-- JointTrajectoryController
|
+-- nanopc_actual_can.sh
      +-- EncosSystemInterface
      +-- DriverCore
      +-- can0 / can1
      +-- JointTrajectoryController
```

Normal ENCOS control mode is POSITION. The Dashboard is not a SocketCAN owner.
