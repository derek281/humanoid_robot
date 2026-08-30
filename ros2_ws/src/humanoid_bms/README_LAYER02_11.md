# Layer 02-11 — Humanoid BMS I2C Driver

## Frozen ROS contract

```text
BMS -> NanoPC T6 I2C/SMBus -> /bms_driver_node -> /battery/status
                                           sensor_msgs/msg/BatteryState
```

`/battery/status` remains the existing Layer 03-05 input. Do not run
`/fake_battery_node` at the same time as this driver.

## Current assumption

The physical BMS protocol is NOT confirmed. The initial I2C backend therefore
uses a configurable 16-bit word-register layout. Defaults follow the common
Smart Battery System convention:

- slave address `0x0B`
- `0x09` voltage in mV
- `0x0A` signed current in mA
- `0x0D` relative SOC in percent
- `0x08` temperature in 0.1 K

Change `config/bms_i2c.yaml` when the actual BMS manual is known.

## Build

```bash
cd /home/member1/robot_project/humanoid_robot/ros2_ws
source /opt/ros/humble/setup.bash
colcon build --packages-select humanoid_bms --symlink-install
source install/setup.bash
```

## Virtual validation first

```bash
ros2 launch humanoid_bms layer02_11_bms_virtual.launch.py
```

In another terminal:

```bash
source /opt/ros/humble/setup.bash
source /home/member1/robot_project/humanoid_robot/ros2_ws/install/setup.bash
ros2 topic info /battery/status -v
ros2 topic hz /battery/status
ros2 topic echo /battery/status --once
```

Expected nominal values include voltage `50.4`, current `-5.0`, percentage
`0.8`, temperature `30.0` and approximately 10 Hz.

## NanoPC T6 I2C bring-up later

Install userspace I2C utilities and Python SMBus support, then identify the
actual enabled bus before using the physical launch. The bus number in the YAML
is only an assumption.

Typical checks:

```bash
ls -l /dev/i2c-*
i2cdetect -l
sudo i2cdetect -y <BUS>
```

After confirming bus, address, register map and electrical voltage levels, edit
`config/bms_i2c.yaml`, then:

```bash
ros2 launch humanoid_bms layer02_11_bms_i2c.launch.py
```

## Important physical note

Do not connect an unknown BMS logic interface directly to NanoPC T6 pins until
its logic voltage, grounding and protocol are confirmed. The software assumes
Linux can already access a safe, electrically compatible I2C/SMBus interface.
