# Layer 05-07.10 Position Reference Generation


## Purpose

Define WBPC conversion from resolved tasks into joint references.


## Output

23 desired joint positions

23 desired joint velocities


## Input

Resolved whole-body solution

Current robot state


## Joint Mapping

Joint name based mapping only.


## Initialization

q_des = current joint position

dq_des = 0


## Hold Behavior

Invalid new solution shall maintain previous valid reference.


## Validation

Reject:

- Missing joint
- Invalid joint count
- NaN value
- Infinite value


## Output Restriction

WBPC outputs:

- Position
- Velocity


WBPC does not output:

- Effort
- Torque
- Current
- CAN command

