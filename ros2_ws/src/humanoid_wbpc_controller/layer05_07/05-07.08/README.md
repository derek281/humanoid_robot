# Layer 05-07.08 Balance Task Interface


## Purpose

Define the interface between Layer 05-06 balance controller and WBPC.


## Source

Layer 05-06 Standing Position Balance Controller.


## Responsibility

Layer 05-06:

- Balance calculation
- COM correction
- Pelvis correction


WBPC:

- Whole body resolution
- Joint reference generation


## Balance Reference

Contains:

- COM reference
- COM velocity reference
- Pelvis position correction
- Pelvis orientation correction


## Priority

Higher than:

- COM task
- Foot task
- Posture task


Lower than:

- Joint limits


## Standing Mode

Layer 05-06 provides standing balance reference to WBPC.


## Future Walking

Layer 05-08 may provide walking balance reference.


## Restriction

WBPC does not generate gait.

