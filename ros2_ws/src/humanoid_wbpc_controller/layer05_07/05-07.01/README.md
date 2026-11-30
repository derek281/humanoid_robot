# Layer 05-07.01 WBPC Architecture Definition


## Purpose

Define the complete architecture boundary of the Whole Body Position Controller.


## Controller Type

Whole Body Position Controller


## Command Mode

Position control


## Command Output

23 joint desired positions

23 joint desired velocities


## Upstream

Layer 05-06 Standing Balance

Future Layer 05-08 Walking


## Downstream

JointTrajectoryController


## Owns

- Whole body kinematics
- Task resolution
- Position reference generation
- Joint limit handling
- Posture optimization


## Does Not Own

- ENCOS communication
- CAN communication
- Motor torque control
- Motor current control
- E-stop
- Power control
- Thermal shutdown
- Fall shutdown
- Walking planner


## Initialization

q_des = current joint position


## Failure Policy

Invalid state or invalid solution shall not generate new motion command.

