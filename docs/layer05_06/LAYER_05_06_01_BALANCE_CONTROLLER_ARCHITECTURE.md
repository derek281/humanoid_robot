# Layer 05-06.01 — Balance Controller Architecture Definition

## Status

IMPLEMENTATION STARTED

## Parent component

Layer 05-06 — LIPM/DCM Balance Controller

## Passed prerequisite

Layer 05-05 — Joint Position Control Foundation
COMPLETE / PASS for accepted software/MuJoCo scope.

## Production actuator architecture

ENCOS actuator mode:
POSITION COMMAND

Final control path:

robot state
  -> 05-06 LIPM/DCM Balance Controller
  -> balance/body reference
  -> 05-07 Whole Body Position Controller
  -> q_des[23]
  -> joint-limit-only software authorization
  -> 05-03 JointTrajectoryController
  -> ENCOS internal position mode

## Layer 05-06 responsibility

Layer 05-06 estimates and regulates dynamic balance.

Primary information:

- joint state
- pelvis IMU
- floating-base state
- contact state
- center of mass state
- support region

Primary internal quantities:

- COM position
- COM velocity
- COM height
- support state
- support center
- LIPM natural frequency
- DCM
- DCM reference
- DCM error
- bounded balance correction

LIPM natural frequency:

omega0 = sqrt(g / zc)

DCM:

xi_x = com_x + com_vx / omega0
xi_y = com_y + com_vy / omega0

## Production output

Layer 05-06 produces balance/body references.

Layer 05-06 does NOT directly own final motor commands.

Production conversion:

balance/body reference
  -> 05-07 WBPC
  -> q_des[23]

## Temporary validation path

Before 05-07 WBPC is available, Layer 05-06 may use a bounded
temporary position-reference adapter for controlled MuJoCo validation.

This adapter is not the final production architecture.

## Command joint contract

command joints:
23

state-only joints:
- left_wrist_yaw_joint
- right_wrist_yaw_joint

## Prohibited production paths

Layer 05-06 shall not use the historical effort/impedance architecture
as its normal actuator path.

NOT production:

LIPM/DCM
  -> JointImpedanceCommand
  -> safe_effort_controller
  -> actuator torque

Layer 05-06 shall not become:

- a torque controller
- an effort controller
- an ENCOS CAN driver
- a ros2_control hardware interface
- a torque-based whole-body controller

## Safety ownership

Layer 05-06 is not the motor authorization gate.

Software trajectory authorization:
joint-limit status only.

Physical E-stop:
independent hardware power-cut authority.

Fall state:
observation only.

Thermal state:
dashboard/diagnostic observation only.

## Walking boundary

Layer 05-06 does not execute footsteps.

A future STEP_REQUIRED or recovery request may be generated.

Footstep generation and walking execution belong to:

Layer 05-08 — Walking Controller

## MPC boundary

MPC is not part of Layer 05-06.

Development sequence:

05-06 LIPM/DCM
  -> 05-07 WBPC
  -> 05-08 Walking
  -> 05-09 MPC

## Initial operating scope

Initial qualification target:

DOUBLE-SUPPORT STANDING

Initial strategy:

COM/support state
  -> LIPM
  -> DCM
  -> DCM error
  -> bounded balance correction

No automatic stepping.

No MPC.

No torque/effort actuator path.

## Section 05-06.01 acceptance conditions

1. Position-command actuator architecture retained.
2. 23-command-joint boundary retained.
3. LIPM/DCM responsibility explicitly defined.
4. WBPC responsibility separated from balance control.
5. Walking responsibility separated from balance control.
6. MPC explicitly deferred.
7. No production effort/torque command path.
8. Layer 05-06 does not directly control ENCOS hardware.
9. Joint-limit-only software trajectory authorization retained.
10. Temporary position-reference adapter allowed only for validation.
