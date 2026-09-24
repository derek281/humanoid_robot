"""
Compatibility shim.

The Dashboard no longer owns SocketCAN and no longer knows whether ENCOS
transport is can0/can1 or vcan0/vcan1.

All callers are redirected to decoded ros2_control state received from:

    /dynamic_joint_states
"""

from .encos_decoded_ros_state_observer import (
    encos_decoded_state_observer,
)


# Backward-compatible symbol for older calibration API imports.
encos_can_observer = (
    encos_decoded_state_observer
)
