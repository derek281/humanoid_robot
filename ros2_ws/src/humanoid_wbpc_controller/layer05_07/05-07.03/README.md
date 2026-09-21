# Layer 05-07.03 Task Priority Definition


## Purpose

Define WBPC hierarchical task priority.


## Priority 1

Hard constraints:

- Joint limits
- Safety constraints
- Support constraints


## Priority 2

Balance task:

- COM correction
- Pelvis correction


## Priority 3

COM and base task:

- Center of mass
- Pelvis position
- Pelvis orientation


## Priority 4

Foot pose task:

- Left foot pose
- Right foot pose


## Priority 5

Posture task:

- Nominal humanoid posture


## Lowest Priority

Null space optimization.


## Rule

Higher priority tasks cannot be violated by lower priority tasks.

