# ASIMO MuJoCo Canonical Scene Policy

## Preserved source

`xmls/asimov.xml`

This is the original extracted ASIMO MJCF source.

Rules:

- Do not edit it.
- Do not add actuators to it.
- Do not change its joints.
- Do not change its mesh paths.
- Use its checksum to verify preservation.

## Canonical integration scene

`xmls/asimov_integration.xml`

This is the working MuJoCo scene for the humanoid project.

Future integration changes belong here, including:

- joint and actuator integration;
- controller-related MJCF settings;
- contact tuning;
- standing keyframes;
- simulated sensor additions;
- ROS 2 bridge requirements.

## Current status

The canonical scene was initialized as an exact copy of the preserved source.

It currently contains no MuJoCo actuators. Actuators are added in a later
Component 00-06 section.
