# Layer 05-07.02 Whole Body State Representation


## Purpose

Define the complete robot state representation used by WBPC.


## Joint State

Robot joint state includes:

- joint name
- joint position
- joint velocity
- timestamp


Command joints:

23


State joints:

25


Joint mapping:

Joint name based mapping only.


## Floating Base State

Contains:

- base position
- base orientation
- linear velocity
- angular velocity


## IMU State

Contains:

- orientation
- angular velocity
- acceleration


## Contact State

Contains:

- left foot contact
- right foot contact
- support state


## Validity

Reject:

- missing state
- NaN value
- stale state
- invalid floating base


## Failure

Invalid state shall not generate WBPC motion reference.

