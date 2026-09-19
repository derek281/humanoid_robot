# Layer 09-08.09 — ENCOS Calibration Mapping Contract

This file freezes the **shape and semantics** of the calibration data that will
later be consumed by the ENCOS `ros2_control` hardware abstraction.

It does not contain physical commissioning results.

## Transform

For each command joint `i`:

```text
q_ROS = s_i * q_motor + b_i
```

where:

- `s_i` is the verified direction sign (`-1` or `+1`)
- `b_i` is the verified zero offset
- unknown values remain `null`

The inverse command transform is:

```text
q_motor_cmd = s_i * (q_ROS_cmd - b_i)
```

## Important

`null` does not mean zero.

A joint whose direction, zero, or limits have not been physically verified
must retain `null` values and `verified: false`.

The two wrist-yaw joints are state-only and are excluded from the 23 command
joint calibration table.

Physical ankle A/B-to-pitch/roll correspondence remains intentionally
unresolved in this layer.

## Command authority

This layer sends no:

- CAN frames
- JTC trajectories
- ros2_control position commands
- ENCOS motor commands

It is a configuration/contract layer only.
