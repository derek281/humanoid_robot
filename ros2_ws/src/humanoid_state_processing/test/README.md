# Tests

This directory contains unit and ROS integration tests for Layer 03
state-processing behavior.

Tests will cover:

- canonical name-based joint mapping;
- malformed JointState rejection;
- IMU validation;
- freshness and timestamp skew;
- simulation-time rollback;
- invalid-state publication;
- F/T independence.
