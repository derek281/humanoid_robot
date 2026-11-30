# Layer 05-07.04 Posture Task


## Purpose

Define the WBPC nominal posture task.


## Priority

Low priority task.


## Objective

Minimize:

q_reference - q_current


## Controlled Areas

Lower body:

- Hip
- Knee
- Ankle


Upper body:

- Shoulder
- Elbow
- Wrist


Waist:

- Waist yaw


Neck:

- Neck yaw
- Neck pitch


## Source

Nominal posture comes from robot pose database.


## Rules

Posture task cannot violate:

- Balance task
- Foot constraints
- Joint limits


## Initialization

Initial posture shall not be zero initialized.

