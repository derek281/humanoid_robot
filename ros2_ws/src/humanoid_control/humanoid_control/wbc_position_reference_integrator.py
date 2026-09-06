"""
Humanoid WBC bounded position-reference integrator.

Layer 05-05.09.

This module converts a 23-joint desired acceleration reference into
a stateful q / qdot / qddot reference.

It intentionally contains no ROS transport and no actuator driver.
"""

from dataclasses import dataclass

import numpy as np

from humanoid_control.wbc_position_reference import (
    COMMAND_JOINT_COUNT,
    JointMotionReference,
    make_joint_motion_reference,
)


def _finite_vector(
    value,
    *,
    name: str,
) -> np.ndarray:

    array = np.asarray(
        value,
        dtype=float,
    )

    if array.shape != (
        COMMAND_JOINT_COUNT,
    ):
        raise ValueError(
            f"{name} must have shape "
            f"({COMMAND_JOINT_COUNT},), "
            f"got {array.shape}"
        )

    if not np.all(
        np.isfinite(
            array
        )
    ):
        raise ValueError(
            f"{name} contains NaN or Inf"
        )

    return array.copy()


@dataclass(frozen=True)
class JointReferenceLimits:

    position_lower: np.ndarray
    position_upper: np.ndarray
    velocity_max: np.ndarray
    acceleration_max: np.ndarray


@dataclass(frozen=True)
class PositionReferenceStepResult:

    reference: JointMotionReference

    acceleration_limited: bool
    velocity_limited: bool
    position_limited: bool

    held: bool
    status: str


def make_joint_reference_limits(
    *,
    position_lower,
    position_upper,
    velocity_max,
    acceleration_max,
) -> JointReferenceLimits:

    q_lower = _finite_vector(
        position_lower,
        name="position_lower",
    )

    q_upper = _finite_vector(
        position_upper,
        name="position_upper",
    )

    v_max = _finite_vector(
        velocity_max,
        name="velocity_max",
    )

    a_max = _finite_vector(
        acceleration_max,
        name="acceleration_max",
    )

    if np.any(
        q_lower >= q_upper
    ):
        raise ValueError(
            "every position lower limit must be "
            "strictly below its upper limit"
        )

    if np.any(
        v_max <= 0.0
    ):
        raise ValueError(
            "every velocity limit must be positive"
        )

    if np.any(
        a_max <= 0.0
    ):
        raise ValueError(
            "every acceleration limit must be positive"
        )

    return JointReferenceLimits(
        position_lower=q_lower,
        position_upper=q_upper,
        velocity_max=v_max,
        acceleration_max=a_max,
    )


class WbcPositionReferenceIntegrator:

    def __init__(
        self,
        *,
        limits: JointReferenceLimits,
        maximum_dt_sec: float,
    ):

        if not np.isfinite(
            maximum_dt_sec
        ):
            raise ValueError(
                "maximum_dt_sec must be finite"
            )

        if maximum_dt_sec <= 0.0:
            raise ValueError(
                "maximum_dt_sec must be positive"
            )

        self._limits = limits
        self._maximum_dt_sec = float(
            maximum_dt_sec
        )

        self._initialized = False

        self._position = None
        self._velocity = None
        self._acceleration = None


    @property
    def initialized(self) -> bool:

        return self._initialized


    def reset(
        self,
        *,
        position,
        velocity,
    ) -> JointMotionReference:

        q = _finite_vector(
            position,
            name="initial_position",
        )

        qdot = _finite_vector(
            velocity,
            name="initial_velocity",
        )

        if np.any(
            q < self._limits.position_lower
        ) or np.any(
            q > self._limits.position_upper
        ):
            raise ValueError(
                "initial position lies outside limits"
            )

        if np.any(
            np.abs(
                qdot
            )
            > self._limits.velocity_max
        ):
            raise ValueError(
                "initial velocity exceeds limits"
            )

        self._position = q
        self._velocity = qdot
        self._acceleration = np.zeros(
            COMMAND_JOINT_COUNT,
            dtype=float,
        )

        self._initialized = True

        return self.snapshot()


    def snapshot(
        self,
    ) -> JointMotionReference:

        if not self._initialized:
            raise RuntimeError(
                "position-reference integrator "
                "is not initialized"
            )

        return make_joint_motion_reference(
            position=self._position,
            velocity=self._velocity,
            acceleration=self._acceleration,
        )


    def hold(
        self,
        *,
        status: str = "HOLD",
    ) -> PositionReferenceStepResult:

        if not self._initialized:
            raise RuntimeError(
                "cannot hold an uninitialized "
                "position-reference integrator"
            )

        self._velocity = np.zeros(
            COMMAND_JOINT_COUNT,
            dtype=float,
        )

        self._acceleration = np.zeros(
            COMMAND_JOINT_COUNT,
            dtype=float,
        )

        return PositionReferenceStepResult(
            reference=self.snapshot(),
            acceleration_limited=False,
            velocity_limited=False,
            position_limited=False,
            held=True,
            status=status,
        )


    def _validate_dt(
        self,
        dt_sec,
    ) -> float:

        try:
            dt = float(
                dt_sec
            )

        except (
            TypeError,
            ValueError,
        ) as exc:

            raise ValueError(
                "dt_sec must be numeric"
            ) from exc

        if not np.isfinite(
            dt
        ):
            raise ValueError(
                "dt_sec must be finite"
            )

        if dt <= 0.0:
            raise ValueError(
                "dt_sec must be positive"
            )

        if dt > self._maximum_dt_sec:
            raise ValueError(
                "dt_sec exceeds configured maximum"
            )

        return dt


    def advance(
        self,
        *,
        desired_acceleration,
        dt_sec,
        accepted_solution: bool,
    ) -> PositionReferenceStepResult:

        if not self._initialized:
            raise RuntimeError(
                "position-reference integrator "
                "must be reset before advance"
            )

        if not bool(
            accepted_solution
        ):
            return self.hold(
                status="WBC_SOLUTION_REJECTED"
            )

        try:

            desired = _finite_vector(
                desired_acceleration,
                name="desired_acceleration",
            )

            dt = self._validate_dt(
                dt_sec
            )

        except Exception:

            # Fail closed:
            # preserve the last safe position and cancel motion.
            self._velocity = np.zeros(
                COMMAND_JOINT_COUNT,
                dtype=float,
            )

            self._acceleration = np.zeros(
                COMMAND_JOINT_COUNT,
                dtype=float,
            )

            raise


        q_previous = self._position.copy()
        qdot_previous = self._velocity.copy()


        # ----------------------------------------------------
        # Acceleration limit.
        # ----------------------------------------------------

        qddot_limited = np.clip(
            desired,
            -self._limits.acceleration_max,
            +self._limits.acceleration_max,
        )

        acceleration_limited = not np.array_equal(
            qddot_limited,
            desired,
        )


        # ----------------------------------------------------
        # Velocity integration and limit.
        # ----------------------------------------------------

        qdot_candidate = (
            qdot_previous
            +
            qddot_limited
            * dt
        )

        qdot_next = np.clip(
            qdot_candidate,
            -self._limits.velocity_max,
            +self._limits.velocity_max,
        )

        velocity_limited = not np.array_equal(
            qdot_next,
            qdot_candidate,
        )


        # ----------------------------------------------------
        # Position integration.
        #
        # Trapezoidal velocity integration:
        #
        # q[k+1] =
        # q[k] + 0.5*(v[k] + v[k+1])*dt
        # ----------------------------------------------------

        q_candidate = (
            q_previous
            +
            0.5
            * (
                qdot_previous
                +
                qdot_next
            )
            * dt
        )

        q_next = np.clip(
            q_candidate,
            self._limits.position_lower,
            self._limits.position_upper,
        )

        position_limited = not np.array_equal(
            q_next,
            q_candidate,
        )


        # ----------------------------------------------------
        # Prevent velocity windup against a position boundary.
        # ----------------------------------------------------

        at_upper = (
            q_next
            >= self._limits.position_upper
        )

        at_lower = (
            q_next
            <= self._limits.position_lower
        )

        outward_upper = (
            at_upper
            &
            (
                qdot_next > 0.0
            )
        )

        outward_lower = (
            at_lower
            &
            (
                qdot_next < 0.0
            )
        )

        outward = (
            outward_upper
            |
            outward_lower
        )

        if np.any(
            outward
        ):

            qdot_next = qdot_next.copy()

            qdot_next[
                outward
            ] = 0.0

            position_limited = True


        # Report acceleration actually realized after every
        # velocity/boundary limit.
        qddot_realized = (
            qdot_next
            -
            qdot_previous
        ) / dt


        # ----------------------------------------------------
        # Final invariants.
        # ----------------------------------------------------

        if np.any(
            q_next
            < self._limits.position_lower
        ) or np.any(
            q_next
            > self._limits.position_upper
        ):
            self.hold(
                status="INTERNAL_LIMIT_FAILURE"
            )

            raise RuntimeError(
                "position integration escaped limits"
            )

        if np.any(
            np.abs(
                qdot_next
            )
            >
            self._limits.velocity_max
            + 1.0e-12
        ):
            self.hold(
                status="INTERNAL_LIMIT_FAILURE"
            )

            raise RuntimeError(
                "velocity integration escaped limits"
            )


        self._position = q_next.copy()
        self._velocity = qdot_next.copy()
        self._acceleration = qddot_realized.copy()


        return PositionReferenceStepResult(
            reference=self.snapshot(),
            acceleration_limited=acceleration_limited,
            velocity_limited=velocity_limited,
            position_limited=position_limited,
            held=False,
            status="ADVANCED",
        )
