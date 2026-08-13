"""
ASIMOV v1 complete WBC runtime dry-run pipeline.

Layer 05-05.12

This module connects the already validated WBC components:

    dynamics equality constraints
    physical inequalities
    quadratic objectives
    QP problem assembly
    persistent OSQP workspace

The resulting optimal torque is exposed only as a dry-run
mathematical result.

This module creates no ROS node and no actuator publisher.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

import numpy as np


from humanoid_control.wbc_dynamics_constraints import (
    build_equality_constraints,
)

from humanoid_control.wbc_inequality_constraints import (
    ContactConstraintParameters,
    build_inequality_constraints,
)

from humanoid_control.wbc_qp_objectives import (
    build_contact_wrench_regularization,
    build_posture_objective,
    build_torque_regularization,
    combine_objectives,
)

from humanoid_control.wbc_qp_problem import (
    build_qp_problem,
)

from humanoid_control.wbc_qp_runtime_workspace import (
    WbcQpRuntimeWorkspace,
)


GENERALIZED_VELOCITY_DIM = 31
ACTUATED_TORQUE_DIM = 23
CANONICAL_JOINT_DIM = 25


CONTACT_MODE_TO_WRENCH_DIM = {
    "FLIGHT": 0,
    "LEFT": 6,
    "RIGHT": 6,
    "DOUBLE": 12,
}


@dataclass(frozen=True)
class WbcRuntimeDryRunSettings:

    posture_weight: float = 10.0
    torque_regularization_weight: float = 0.01
    wrench_regularization_weight: float = 0.001
    hessian_regularization: float = 1.0e-8


@dataclass(frozen=True)
class WbcRuntimeCycleInput:

    input_ready: bool
    invalid_reason: str

    contact_mode: str

    mass_matrix: np.ndarray
    nonlinear_effects: np.ndarray

    selection_matrix: np.ndarray

    contact_jacobian: np.ndarray
    contact_jdot_v: np.ndarray

    torque_limits: np.ndarray

    contact_parameters: ContactConstraintParameters

    desired_joint_acceleration: np.ndarray

    additional_objectives: Sequence = ()


@dataclass(frozen=True)
class WbcRuntimeDryRunResult:

    input_ready: bool
    qp_attempted: bool
    accepted: bool

    contact_mode: str
    contact_wrench_dim: int

    decision_dim: Optional[int]

    status: str
    reason: str

    generalized_acceleration: Optional[np.ndarray]
    dry_run_torque: Optional[np.ndarray]
    contact_wrench: Optional[np.ndarray]

    solver_iterations: Optional[int]

    workspace_setup_count: Optional[int]
    workspace_update_count: Optional[int]
    workspace_solve_count: Optional[int]


def _finite_vector(
    value,
    expected_dim: int,
    *,
    name: str,
) -> np.ndarray:

    vector = np.asarray(
        value,
        dtype=float,
    ).reshape(-1)

    if vector.shape != (
        expected_dim,
    ):
        raise ValueError(
            f"{name} must have shape "
            f"({expected_dim},)"
        )

    if not np.all(
        np.isfinite(vector)
    ):
        raise ValueError(
            f"{name} contains non-finite values"
        )

    return vector


def _finite_matrix(
    value,
    expected_shape,
    *,
    name: str,
) -> np.ndarray:

    matrix = np.asarray(
        value,
        dtype=float,
    )

    if matrix.shape != expected_shape:
        raise ValueError(
            f"{name} must have shape "
            f"{expected_shape}"
        )

    if not np.all(
        np.isfinite(matrix)
    ):
        raise ValueError(
            f"{name} contains non-finite values"
        )

    return matrix


def _contact_wrench_dimension(
    contact_mode: str,
) -> int:

    mode = str(
        contact_mode
    ).strip().upper()

    if mode not in CONTACT_MODE_TO_WRENCH_DIM:
        raise ValueError(
            "unsupported contact mode: "
            f"{contact_mode}"
        )

    return int(
        CONTACT_MODE_TO_WRENCH_DIM[
            mode
        ]
    )


class WbcRuntimeDryRunPipeline:
    """
    Complete dry-run mathematical WBC cycle.

    A persistent OSQP workspace is retained independently
    for each contact-wrench dimension.
    """

    def __init__(
        self,
        *,
        settings: Optional[
            WbcRuntimeDryRunSettings
        ] = None,
    ) -> None:

        if settings is None:
            settings = (
                WbcRuntimeDryRunSettings()
            )

        self._settings = settings

        self._workspaces = {}

    @property
    def workspace_dimensions(self):

        return tuple(
            sorted(
                self._workspaces.keys()
            )
        )

    def _rejected(
        self,
        *,
        input_ready: bool,
        qp_attempted: bool,
        contact_mode: str,
        contact_wrench_dim: int,
        decision_dim: Optional[int],
        status: str,
        reason: str,
    ) -> WbcRuntimeDryRunResult:

        return WbcRuntimeDryRunResult(
            input_ready=input_ready,
            qp_attempted=qp_attempted,
            accepted=False,

            contact_mode=contact_mode,
            contact_wrench_dim=(
                contact_wrench_dim
            ),

            decision_dim=decision_dim,

            status=status,
            reason=reason,

            generalized_acceleration=None,
            dry_run_torque=None,
            contact_wrench=None,

            solver_iterations=None,

            workspace_setup_count=None,
            workspace_update_count=None,
            workspace_solve_count=None,
        )

    def run_cycle(
        self,
        cycle: WbcRuntimeCycleInput,
    ) -> WbcRuntimeDryRunResult:

        mode = str(
            cycle.contact_mode
        ).strip().upper()

        try:
            contact_dim = (
                _contact_wrench_dimension(
                    mode
                )
            )

        except ValueError as exc:

            return self._rejected(
                input_ready=bool(
                    cycle.input_ready
                ),
                qp_attempted=False,
                contact_mode=mode,
                contact_wrench_dim=-1,
                decision_dim=None,
                status="INVALID_CONTACT_MODE",
                reason=str(exc),
            )

        decision_dim = (
            GENERALIZED_VELOCITY_DIM
            + ACTUATED_TORQUE_DIM
            + contact_dim
        )

        # ------------------------------------------------
        # Global readiness gate.
        # ------------------------------------------------

        if not cycle.input_ready:

            reason = (
                str(
                    cycle.invalid_reason
                ).strip()
                or "runtime input not ready"
            )

            return self._rejected(
                input_ready=False,
                qp_attempted=False,
                contact_mode=mode,
                contact_wrench_dim=(
                    contact_dim
                ),
                decision_dim=(
                    decision_dim
                ),
                status="INPUT_NOT_READY",
                reason=reason,
            )

        # ------------------------------------------------
        # Validate cycle data.
        # ------------------------------------------------

        try:

            mass_matrix = _finite_matrix(
                cycle.mass_matrix,
                (
                    GENERALIZED_VELOCITY_DIM,
                    GENERALIZED_VELOCITY_DIM,
                ),
                name="mass_matrix",
            )

            nonlinear_effects = (
                _finite_vector(
                    cycle.nonlinear_effects,
                    GENERALIZED_VELOCITY_DIM,
                    name="nonlinear_effects",
                )
            )

            selection_matrix = (
                _finite_matrix(
                    cycle.selection_matrix,
                    (
                        ACTUATED_TORQUE_DIM,
                        GENERALIZED_VELOCITY_DIM,
                    ),
                    name="selection_matrix",
                )
            )

            contact_jacobian = (
                _finite_matrix(
                    cycle.contact_jacobian,
                    (
                        contact_dim,
                        GENERALIZED_VELOCITY_DIM,
                    ),
                    name="contact_jacobian",
                )
            )

            contact_jdot_v = (
                _finite_vector(
                    cycle.contact_jdot_v,
                    contact_dim,
                    name="contact_jdot_v",
                )
            )

            torque_limits = (
                _finite_vector(
                    cycle.torque_limits,
                    ACTUATED_TORQUE_DIM,
                    name="torque_limits",
                )
            )

            desired_joint_acceleration = (
                _finite_vector(
                    cycle.desired_joint_acceleration,
                    CANONICAL_JOINT_DIM,
                    name=(
                        "desired_joint_acceleration"
                    ),
                )
            )

        except ValueError as exc:

            return self._rejected(
                input_ready=True,
                qp_attempted=False,
                contact_mode=mode,
                contact_wrench_dim=(
                    contact_dim
                ),
                decision_dim=(
                    decision_dim
                ),
                status="INVALID_CYCLE_INPUT",
                reason=str(exc),
            )

        # ------------------------------------------------
        # Equality constraints.
        # ------------------------------------------------

        try:

            equality = (
                build_equality_constraints(
                    mass_matrix,
                    nonlinear_effects,
                    selection_matrix,
                    contact_jacobian,
                    contact_jdot_v,
                )
            )

            inequality = (
                build_inequality_constraints(
                    torque_limits,
                    contact_dim,
                    cycle.contact_parameters,
                )
            )

            posture_objective = (
                build_posture_objective(
                    desired_joint_acceleration,
                    weight=(
                        self._settings.posture_weight
                    ),
                    contact_wrench_dim=(
                        contact_dim
                    ),
                )
            )

            torque_objective = (
                build_torque_regularization(
                    weight=(
                        self._settings
                        .torque_regularization_weight
                    ),
                    contact_wrench_dim=(
                        contact_dim
                    ),
                )
            )

            objectives = [
                posture_objective,
                torque_objective,
            ]

            if contact_dim > 0:

                objectives.append(
                    build_contact_wrench_regularization(
                        weight=(
                            self._settings
                            .wrench_regularization_weight
                        ),
                        contact_wrench_dim=(
                            contact_dim
                        ),
                    )
                )

            objectives.extend(
                list(
                    cycle.additional_objectives
                )
            )

            quadratic_objective = (
                combine_objectives(
                    objectives,
                    regularization=(
                        self._settings
                        .hessian_regularization
                    ),
                )
            )

            problem = build_qp_problem(
                hessian=(
                    quadratic_objective.hessian
                ),
                gradient=(
                    quadratic_objective.gradient
                ),

                equality_matrix=(
                    equality.equality_matrix
                ),
                equality_vector=(
                    equality.equality_vector
                ),

                inequality_matrix=(
                    inequality.matrix
                ),
                inequality_lower=(
                    inequality.lower_bound
                ),
                inequality_upper=(
                    inequality.upper_bound
                ),

                contact_wrench_dim=(
                    contact_dim
                ),
            )

        except Exception as exc:

            return self._rejected(
                input_ready=True,
                qp_attempted=False,
                contact_mode=mode,
                contact_wrench_dim=(
                    contact_dim
                ),
                decision_dim=(
                    decision_dim
                ),
                status="QP_BUILD_FAILED",
                reason=str(exc),
            )

        # ------------------------------------------------
        # Workspace selection.
        #
        # LEFT and RIGHT share the 6-D workspace structure.
        # ------------------------------------------------

        workspace = self._workspaces.get(
            contact_dim
        )

        try:

            if workspace is None:

                workspace = (
                    WbcQpRuntimeWorkspace(
                        problem
                    )
                )

                self._workspaces[
                    contact_dim
                ] = workspace

            result = (
                workspace.update_and_solve(
                    problem
                )
            )

        except Exception as exc:

            return self._rejected(
                input_ready=True,
                qp_attempted=True,
                contact_mode=mode,
                contact_wrench_dim=(
                    contact_dim
                ),
                decision_dim=(
                    decision_dim
                ),
                status="SOLVER_PIPELINE_ERROR",
                reason=str(exc),
            )

        if not result.accepted:

            return WbcRuntimeDryRunResult(
                input_ready=True,
                qp_attempted=True,
                accepted=False,

                contact_mode=mode,
                contact_wrench_dim=(
                    contact_dim
                ),

                decision_dim=(
                    decision_dim
                ),

                status=result.status,
                reason=result.reason,

                generalized_acceleration=None,
                dry_run_torque=None,
                contact_wrench=None,

                solver_iterations=(
                    result.iteration_count
                ),

                workspace_setup_count=(
                    result.setup_count
                ),
                workspace_update_count=(
                    result.update_count
                ),
                workspace_solve_count=(
                    result.solve_count
                ),
            )

        # ------------------------------------------------
        # Successful dry-run result.
        # ------------------------------------------------

        return WbcRuntimeDryRunResult(
            input_ready=True,
            qp_attempted=True,
            accepted=True,

            contact_mode=mode,
            contact_wrench_dim=(
                contact_dim
            ),

            decision_dim=(
                decision_dim
            ),

            status=result.status,
            reason="OK",

            generalized_acceleration=(
                result.generalized_acceleration.copy()
            ),

            dry_run_torque=(
                result.actuator_torque.copy()
            ),

            contact_wrench=(
                result.contact_wrench.copy()
            ),

            solver_iterations=(
                result.iteration_count
            ),

            workspace_setup_count=(
                result.setup_count
            ),
            workspace_update_count=(
                result.update_count
            ),
            workspace_solve_count=(
                result.solve_count
            ),
        )
