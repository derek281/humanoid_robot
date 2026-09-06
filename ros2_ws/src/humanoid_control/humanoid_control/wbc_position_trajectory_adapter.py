"""
Humanoid WBC position-trajectory adapter.

Layer 05-05.10.

This module converts a validated canonical 23-joint
JointMotionReference into a trajectory_msgs/JointTrajectory.

It intentionally does NOT publish the message.

Publication authorization, command-source arbitration,
fault handling and runtime enablement are handled by later
safety/supervisor integration.
"""

from typing import Sequence

import numpy as np

from trajectory_msgs.msg import (
    JointTrajectory,
    JointTrajectoryPoint,
)

from humanoid_control.wbc_position_reference import (
    COMMAND_JOINT_COUNT,
    JointMotionReference,
    make_joint_motion_reference,
)


STATE_ONLY_JOINTS = {
    "left_wrist_yaw_joint",
    "right_wrist_yaw_joint",
}


def _validate_joint_order(
    joint_names: Sequence[str],
) -> tuple[str, ...]:

    names = tuple(
        joint_names
    )

    if len(
        names
    ) != COMMAND_JOINT_COUNT:
        raise ValueError(
            "command joint order must contain "
            f"{COMMAND_JOINT_COUNT} joints"
        )

    if any(
        not isinstance(
            name,
            str,
        )
        or not name.strip()
        for name in names
    ):
        raise ValueError(
            "every command joint name must be "
            "a non-empty string"
        )

    if len(
        set(
            names
        )
    ) != COMMAND_JOINT_COUNT:
        raise ValueError(
            "command joint names must be unique"
        )

    forbidden = (
        set(
            names
        )
        &
        STATE_ONLY_JOINTS
    )

    if forbidden:
        raise ValueError(
            "state-only wrist joint appears in "
            "command trajectory: "
            + ", ".join(
                sorted(
                    forbidden
                )
            )
        )

    return names


def _validate_horizon(
    time_from_start_sec,
) -> float:

    try:

        horizon = float(
            time_from_start_sec
        )

    except (
        TypeError,
        ValueError,
    ) as exc:

        raise ValueError(
            "time_from_start_sec must be numeric"
        ) from exc

    if not np.isfinite(
        horizon
    ):
        raise ValueError(
            "time_from_start_sec must be finite"
        )

    if horizon <= 0.0:
        raise ValueError(
            "time_from_start_sec must be positive"
        )

    return horizon


def _duration_fields(
    seconds: float,
) -> tuple[int, int]:

    whole_seconds = int(
        np.floor(
            seconds
        )
    )

    fractional = (
        seconds
        -
        whole_seconds
    )

    nanoseconds = int(
        round(
            fractional
            * 1_000_000_000
        )
    )

    if nanoseconds >= 1_000_000_000:

        whole_seconds += 1

        nanoseconds -= 1_000_000_000

    if whole_seconds < 0:
        raise ValueError(
            "duration seconds became negative"
        )

    if not (
        0
        <= nanoseconds
        < 1_000_000_000
    ):
        raise ValueError(
            "duration nanoseconds out of range"
        )

    return (
        whole_seconds,
        nanoseconds,
    )


class WbcPositionTrajectoryAdapter:
    """
    Stateless conversion from canonical WBC reference to one
    short-horizon JointTrajectory message.

    The command_joint_order supplied here must come from the
    authoritative Layer 05-03 / WBC joint contract.
    """

    def __init__(
        self,
        *,
        authoritative_command_joint_order:
            Sequence[str],
    ):

        self._joint_names = (
            _validate_joint_order(
                authoritative_command_joint_order
            )
        )


    @property
    def joint_names(
        self,
    ) -> tuple[str, ...]:

        return self._joint_names


    def build_trajectory(
        self,
        *,
        reference: JointMotionReference,
        time_from_start_sec,
    ) -> JointTrajectory:

        if not isinstance(
            reference,
            JointMotionReference,
        ):
            raise TypeError(
                "reference must be JointMotionReference"
            )

        # Re-validate/copy the canonical vectors so malformed
        # arrays cannot silently enter a ROS trajectory message.
        canonical = make_joint_motion_reference(
            position=reference.position,
            velocity=reference.velocity,
            acceleration=reference.acceleration,
        )

        horizon = _validate_horizon(
            time_from_start_sec
        )

        sec, nanosec = _duration_fields(
            horizon
        )


        trajectory = JointTrajectory()

        trajectory.joint_names = list(
            self._joint_names
        )


        point = JointTrajectoryPoint()

        point.positions = (
            canonical.position.tolist()
        )

        point.velocities = (
            canonical.velocity.tolist()
        )

        point.accelerations = (
            canonical.acceleration.tolist()
        )

        # Effort intentionally remains empty.
        point.effort = []

        point.time_from_start.sec = sec
        point.time_from_start.nanosec = nanosec


        trajectory.points = [
            point,
        ]

        # Header stamp intentionally remains zero.
        #
        # Runtime publication/start-time policy is not owned by
        # this pure conversion layer.
        return trajectory
