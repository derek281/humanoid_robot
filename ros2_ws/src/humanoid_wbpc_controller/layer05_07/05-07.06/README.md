# Layer 05-07.06 Foot Pose Task


## Purpose

Define the WBPC foot pose task interface.


## Foot Tasks

Supported:

- Left foot pose
- Right foot pose


## Foot State

Contains:

- position
- orientation


## Standing Mode

Both feet are support feet.

Foot task prevents unwanted movement.


## Walking Mode

Future Layer 05-08 provides:

- foot trajectory
- foot reference


WBPC only resolves the requested foot task.


## Priority

Higher than posture task.

Lower than hard constraints.


## Restrictions

Foot task cannot violate:

- Joint limits
- Balance constraints
- Hard constraints

