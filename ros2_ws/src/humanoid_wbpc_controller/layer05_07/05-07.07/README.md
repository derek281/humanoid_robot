# Layer 05-07.07 Joint Limit Task


## Purpose

Define WBPC joint limit handling.


## Priority

Highest priority constraint.


## Constraint

q_min <= q <= q_max


## Scope

23 command joints.


## Joint Limit Source

Robot model:

- URDF
- Hardware specification


## Margin

Operating range shall include safety margin.


## Responsibility

Joint limit task:

- Checks requested configuration
- Prevents invalid solution
- Modifies lower priority tasks


## Does Not Control

- Motor power
- E-stop
- Hardware shutdown


## Failure

Joint limit violation shall not generate new motion reference.

