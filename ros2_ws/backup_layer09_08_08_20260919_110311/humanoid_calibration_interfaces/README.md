# humanoid_calibration_interfaces

Layer 09-08.08 ROS 2 calibration interface contract.

This package is intentionally **interface-only**.

It defines:

- `CalibrationJointState.msg`
- `CalibrationRobotState.msg`
- `CalibrationContract.msg`
- `ValidateCalibrationJoint.srv`
- `GetCalibrationContract.srv`

It does **not** contain:

- a motor command publisher
- a trajectory publisher
- a CAN sender
- a JTC client
- a ros2_control command path
- an ENCOS hardware command path

## Null/unknown semantics

ROS primitive numeric fields cannot represent JSON `null`. Therefore each
nullable numeric value has an explicit `*_valid` flag.

Example:

```text
zero_offset_rad: 0.0
zero_offset_valid: false
```

means **UNKNOWN**, not a physical zero offset of `0.0 rad`.

## Verification

Validation and verification are separate states.

A joint may be marked `verified=true` only by a later explicit operator
verification action after the complete calibration record has passed
validation.

## Hardware authority

This package does not authorize or command physical motion.
