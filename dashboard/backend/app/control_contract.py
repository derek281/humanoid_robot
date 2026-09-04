"""Shared dashboard simulation joint-control contract.

IMPORTANT:
These limits are for the current dashboard/software simulation only.
They are NOT validated physical actuator safety limits.
"""

# Joint position command envelope used by the dashboard simulator.
SIM_Q_DES_MIN = -3.2
SIM_Q_DES_MAX = 3.2

# Gain envelope.
#
# The maximum Kp is intentionally 180 because 180 is already the
# highest default gain used by the existing simulator (knee joints).
SIM_KP_MIN = 0.0
SIM_KP_MAX = 180.0

SIM_KD_MIN = 0.0
SIM_KD_MAX = 5.0

# Feed-forward torque-like simulation term.
SIM_TAU_FF_MIN = -5.0
SIM_TAU_FF_MAX = 5.0

# Existing simulator defaults.
SIM_DEFAULT_KP = 100.0
SIM_KNEE_KP = 180.0

SIM_DEFAULT_KD = 3.0
SIM_KNEE_KD = 5.0


def default_sim_kp(joint_name: str) -> float:
    """Return the simulator's default Kp for a joint."""
    return (
        SIM_KNEE_KP
        if "knee" in joint_name
        else SIM_DEFAULT_KP
    )


def default_sim_kd(joint_name: str) -> float:
    """Return the simulator's default Kd for a joint."""
    return (
        SIM_KNEE_KD
        if "knee" in joint_name
        else SIM_DEFAULT_KD
    )
