"""Per-joint command-limit contract for the dashboard simulator.

IMPORTANT
---------
These values are software/simulation command limits.

They are NOT validated physical:
- mechanical hard-stop limits,
- maximum joint velocities,
- maximum actuator torques,
- motor-controller safety limits.

Real hardware limits must replace or refine this contract during
physical robot integration.
"""

from dataclasses import asdict, dataclass

from .control_contract import (
    SIM_KD_MAX,
    SIM_KD_MIN,
    SIM_KP_MAX,
    SIM_KP_MIN,
    SIM_Q_DES_MAX,
    SIM_Q_DES_MIN,
    SIM_TAU_FF_MAX,
    SIM_TAU_FF_MIN,
)


JOINT_NAMES = (
    "left_hip_yaw",
    "left_hip_roll",
    "left_hip_pitch",
    "left_knee",
    "left_ankle_pitch",
    "left_ankle_roll",
    "right_hip_yaw",
    "right_hip_roll",
    "right_hip_pitch",
    "right_knee",
    "right_ankle_pitch",
    "right_ankle_roll",
    "left_shoulder_pitch",
    "left_shoulder_roll",
    "left_elbow",
    "right_shoulder_pitch",
    "right_shoulder_roll",
    "right_elbow",
    "neck_yaw",
    "neck_pitch",
)


@dataclass(frozen=True)
class JointLimits:
    name: str

    # Current dashboard simulation position-command envelope.
    #
    # These are NOT yet claimed to be the robot's real mechanical
    # joint limits.
    q_min: float
    q_max: float

    # None means that a physical/validated limit has not yet been
    # established.
    dq_max: float | None
    tau_max: float | None

    # Current simulation control-gain/feed-forward contract.
    kp_min: float
    kp_max: float

    kd_min: float
    kd_max: float

    tau_ff_min: float
    tau_ff_max: float


def _make_limit(name: str) -> JointLimits:
    return JointLimits(
        name=name,

        q_min=SIM_Q_DES_MIN,
        q_max=SIM_Q_DES_MAX,

        # Do not invent physical velocity or torque limits.
        dq_max=None,
        tau_max=None,

        kp_min=SIM_KP_MIN,
        kp_max=SIM_KP_MAX,

        kd_min=SIM_KD_MIN,
        kd_max=SIM_KD_MAX,

        tau_ff_min=SIM_TAU_FF_MIN,
        tau_ff_max=SIM_TAU_FF_MAX,
    )


JOINT_LIMITS = {
    name: _make_limit(name)
    for name in JOINT_NAMES
}


def get_joint_limits(
    joint_name: str,
) -> JointLimits | None:
    """Return limits for one known joint."""

    return JOINT_LIMITS.get(joint_name)


def validate_joint_command(
    joint_name: str,
    *,
    q_des: float,
    kp: float,
    kd: float,
    tau_ff: float,
) -> tuple[bool, str]:
    """Validate a calibration/joint command before state mutation."""

    limits = get_joint_limits(joint_name)

    if limits is None:
        return (
            False,
            f"unknown joint: {joint_name}",
        )

    if not (
        limits.q_min
        <= q_des
        <= limits.q_max
    ):
        return (
            False,
            (
                f"q_des out of range for {joint_name}: "
                f"{q_des}; allowed "
                f"[{limits.q_min}, {limits.q_max}]"
            ),
        )

    if not (
        limits.kp_min
        <= kp
        <= limits.kp_max
    ):
        return (
            False,
            (
                f"kp out of range for {joint_name}: "
                f"{kp}; allowed "
                f"[{limits.kp_min}, {limits.kp_max}]"
            ),
        )

    if not (
        limits.kd_min
        <= kd
        <= limits.kd_max
    ):
        return (
            False,
            (
                f"kd out of range for {joint_name}: "
                f"{kd}; allowed "
                f"[{limits.kd_min}, {limits.kd_max}]"
            ),
        )

    if not (
        limits.tau_ff_min
        <= tau_ff
        <= limits.tau_ff_max
    ):
        return (
            False,
            (
                f"tau_ff out of range for {joint_name}: "
                f"{tau_ff}; allowed "
                f"[{limits.tau_ff_min}, "
                f"{limits.tau_ff_max}]"
            ),
        )

    return (
        True,
        "joint command within software limits",
    )


def limits_payload() -> list[dict]:
    """JSON-compatible limits for dashboard/API inspection."""

    return [
        asdict(JOINT_LIMITS[name])
        for name in JOINT_NAMES
    ]
