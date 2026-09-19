# Layer 09-08.10 — Physical Direction Calibration Preparation

This layer prepares the first physical calibration operation but **does not
move the robot**.

## Purpose

Direction calibration will eventually determine, for each command joint:

```text
direction_sign ∈ {-1, +1}
```

from measured motor/encoder response.

It must never be guessed from CAD appearance, UI labels, nominal motor
orientation, or another joint.

## Required future command behavior

When physical direction testing is enabled in a later layer:

1. Read measured `q_actual` for all 23 command joints.
2. Copy all 23 values into the outgoing target vector.
3. Modify **only the selected joint** by a configured small test delta.
4. Send the complete 23-joint target through the established
   `JointTrajectoryController` path.
5. The existing software authorization condition remains **joint-limit
   status only**.
6. Observe the encoder response.
7. Derive candidate sign from the measured response.
8. Require explicit operator confirmation.
9. Save only after confirmation.

This prevents the other 22 command joints from receiving arbitrary or stale
targets during a selected-joint test.

## Not used as software authorization gates

- E-stop: independent physical power-cut function.
- Fall state: observation only.
- Thermal state: observation only.

## Layer 09-08.10 output state

No physical movement is enabled here.

```text
test_delta_rad: null
test_delta_configured: false
physical_output.enabled: false
```

The test delta must be chosen only after the real joint has enough physical
clearance to move in both directions.

## Runtime observation helper

`check_direction_calibration_runtime_readiness.py` performs read-only ROS
queries for controller and topic visibility. It sends no trajectory, CAN, or
ENCOS command.
