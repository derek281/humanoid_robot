# Runtime configuration

This directory contains ROS parameter files owned by
`humanoid_state_processing`.

The future `state_aggregator.yaml` file will contain only runtime-adjustable
parameters. Architectural invariants remain frozen in the contracts installed
by `humanoid_control_msgs`.

Runtime configuration must not introduce:

- F/T or wrench subscriptions;
- force-z or CoP dependencies;
- simulator contact-truth dependencies;
- actuator command outputs;
- standing, balance, or walking behavior.
