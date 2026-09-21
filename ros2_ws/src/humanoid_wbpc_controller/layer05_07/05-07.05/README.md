# Layer 05-07.05 COM Task Interface


## Purpose

Define the WBPC Center of Mass task interface.


## Role

Convert balance reference into whole-body joint motion.


## Objective

COM error:

p_com_reference - p_com_current


## Priority

Higher than posture task.

Lower than hard constraints.


## Input Source

Layer 05-06 balance controller.


Future input:

Layer 05-08 walking controller.


## Output

COM correction is resolved by WBPC into:

- joint position reference
- joint velocity reference


## Constraints

COM task cannot violate:

- Joint limits
- Foot constraints
- Hard constraints

