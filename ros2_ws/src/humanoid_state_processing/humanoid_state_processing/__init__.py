"""Hardware-independent state-processing nodes for the ASIMOV v1 robot.

This package owns Layer 03 robot-state validation and synchronization.

It must not contain:
- actuator command generation;
- CAN hardware-adapter logic;
- standing or walking control;
- mandatory F/T, wrench, force-z, or CoP dependencies.
"""


# Public Python symbols will be added explicitly as Layer 03 nodes are created.
__all__ = []
