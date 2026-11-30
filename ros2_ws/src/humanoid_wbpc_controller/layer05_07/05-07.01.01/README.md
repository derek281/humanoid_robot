Layer 05-07.01.01

WBPC Functional Boundary


Controller:
Whole Body Position Controller


Purpose:

Convert whole body task references into:

- 23 joint desired positions
- 23 joint desired velocities


Input:

- Joint state
- Floating base state
- Balance reference
- Task reference


Output:

- q_des[23]
- dq_des[23]


WBPC owns:

- Whole body kinematics
- Task resolution
- Position reference generation


WBPC does not own:

- ENCOS driver
- CAN communication
- Motor current control
- Torque control
- E-stop
- Power control
- Thermal shutdown
- Walking planner
- Footstep planner


Downstream:

JointTrajectoryController


Command mode:

Position control only


Initialization:

q_des = current joint position


Failure:

Invalid solution shall not create motion command.
