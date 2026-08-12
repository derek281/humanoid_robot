"""
ASIMOV v1 WBC QP solver backend.

Layer 05-05.10

Solves the solver-independent WBC problem produced by
wbc_qp_problem.py.

Decision vector:

    x = [vdot, tau, lambda]

where:

    vdot   : 31 generalized accelerations
    tau    : 23 actuator torques
    lambda : 0 / 6 / 12 contact-wrench variables

This module:

- invokes a numerical QP solver,
- validates solver status,
- validates the primal solution,
- separates vdot / tau / lambda,
- fails closed on solver failure.

This module DOES NOT:

- create middleware nodes,
- create command publishers,
- write actuator-command topics,
- interact with the safety-command path,
- authorize physical actuator output.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np


GENERALIZED_ACCELERATION_DIM = 31
ACTUATED_TORQUE_DIM = 23


@dataclass(frozen=True)
class WbcQpSolverSettings:
    """
    Initial deterministic solver settings.

    Runtime performance tuning and persistent workspace reuse
    are deliberately outside Layer 05-05.10.
    """

    absolute_tolerance: float = 1.0e-5
    relative_tolerance: float = 1.0e-5
    maximum_iterations: int = 4000
    verbose: bool = False


@dataclass(frozen=True)
class WbcQpSolveResult:
    """
    Fail-closed WBC solver result.

    Solution vectors are exposed only when accepted=True.
    """

    accepted: bool

    backend: str
    status: str
    status_value: Optional[int]

    objective_value: Optional[float]
    iteration_count: Optional[int]

    primal_residual: Optional[float]
    dual_residual: Optional[float]

    solve_time_sec: Optional[float]
    run_time_sec: Optional[float]

    decision_dim: int
    contact_wrench_dim: int

    primal_solution: Optional[np.ndarray]

    generalized_acceleration: Optional[np.ndarray]
    actuator_torque: Optional[np.ndarray]
    contact_wrench: Optional[np.ndarray]

    reason: str


def _safe_float(
    value,
) -> Optional[float]:

    if value is None:
        return None

    try:
        converted = float(value)
    except (
        TypeError,
        ValueError,
    ):
        return None

    if not np.isfinite(converted):
        return None

    return converted


def _safe_int(
    value,
) -> Optional[int]:

    if value is None:
        return None

    try:
        return int(value)
    except (
        TypeError,
        ValueError,
    ):
        return None


def _info_attribute(
    info,
    *names,
):

    for name in names:

        if hasattr(
            info,
            name,
        ):
            return getattr(
                info,
                name,
            )

    return None


def _failure_result(
    *,
    problem,
    status: str,
    status_value: Optional[int],
    reason: str,
    objective_value: Optional[float] = None,
    iteration_count: Optional[int] = None,
    primal_residual: Optional[float] = None,
    dual_residual: Optional[float] = None,
    solve_time_sec: Optional[float] = None,
    run_time_sec: Optional[float] = None,
) -> WbcQpSolveResult:

    return WbcQpSolveResult(
        accepted=False,

        backend="OSQP",
        status=str(status),
        status_value=status_value,

        objective_value=objective_value,
        iteration_count=iteration_count,

        primal_residual=primal_residual,
        dual_residual=dual_residual,

        solve_time_sec=solve_time_sec,
        run_time_sec=run_time_sec,

        decision_dim=int(
            problem.decision_dim
        ),
        contact_wrench_dim=int(
            problem.contact_wrench_dim
        ),

        primal_solution=None,

        generalized_acceleration=None,
        actuator_torque=None,
        contact_wrench=None,

        reason=str(reason),
    )


def _validate_settings(
    settings: WbcQpSolverSettings,
) -> None:

    if (
        not np.isfinite(
            settings.absolute_tolerance
        )
        or settings.absolute_tolerance <= 0.0
    ):
        raise ValueError(
            "absolute_tolerance must be "
            "finite and positive"
        )

    if (
        not np.isfinite(
            settings.relative_tolerance
        )
        or settings.relative_tolerance <= 0.0
    ):
        raise ValueError(
            "relative_tolerance must be "
            "finite and positive"
        )

    if settings.maximum_iterations <= 0:
        raise ValueError(
            "maximum_iterations must be positive"
        )


def solve_qp_problem(
    problem,
    *,
    settings: Optional[
        WbcQpSolverSettings
    ] = None,
) -> WbcQpSolveResult:
    """
    Solve one WBC quadratic program using OSQP.

    Only exact OSQP status "solved" is accepted.

    "solved inaccurate" and every failure/infeasibility
    condition remain fail-closed in this baseline layer.
    """

    if settings is None:
        settings = (
            WbcQpSolverSettings()
        )

    _validate_settings(
        settings
    )

    # --------------------------------------------------
    # Lazy imports.
    #
    # This keeps package import/build independent from
    # solver availability. Actual solving requires the
    # backend.
    # --------------------------------------------------

    try:
        import osqp
        from scipy import sparse

    except ImportError as exc:

        return _failure_result(
            problem=problem,
            status="BACKEND_UNAVAILABLE",
            status_value=None,
            reason=(
                "OSQP/SciPy backend unavailable: "
                f"{exc}"
            ),
        )

    # --------------------------------------------------
    # Validate solver-facing dimensions.
    # --------------------------------------------------

    decision_dim = int(
        problem.decision_dim
    )

    if problem.hessian.shape != (
        decision_dim,
        decision_dim,
    ):
        return _failure_result(
            problem=problem,
            status="INVALID_PROBLEM",
            status_value=None,
            reason="Hessian dimension mismatch",
        )

    if problem.gradient.shape != (
        decision_dim,
    ):
        return _failure_result(
            problem=problem,
            status="INVALID_PROBLEM",
            status_value=None,
            reason="gradient dimension mismatch",
        )

    if (
        problem.constraint_matrix.shape[1]
        != decision_dim
    ):
        return _failure_result(
            problem=problem,
            status="INVALID_PROBLEM",
            status_value=None,
            reason=(
                "constraint decision dimension "
                "mismatch"
            ),
        )

    constraint_rows = int(
        problem.constraint_matrix.shape[0]
    )

    if problem.constraint_lower.shape != (
        constraint_rows,
    ):
        return _failure_result(
            problem=problem,
            status="INVALID_PROBLEM",
            status_value=None,
            reason="lower-bound dimension mismatch",
        )

    if problem.constraint_upper.shape != (
        constraint_rows,
    ):
        return _failure_result(
            problem=problem,
            status="INVALID_PROBLEM",
            status_value=None,
            reason="upper-bound dimension mismatch",
        )

    # --------------------------------------------------
    # Solver representation.
    #
    # P is supplied as an upper-triangular CSC matrix.
    # A uses canonical CSC sparse storage.
    # --------------------------------------------------

    try:

        hessian = np.asarray(
            problem.hessian,
            dtype=float,
        )

        gradient = np.asarray(
            problem.gradient,
            dtype=float,
        ).reshape(-1)

        constraint_matrix = np.asarray(
            problem.constraint_matrix,
            dtype=float,
        )

        lower = np.asarray(
            problem.constraint_lower,
            dtype=float,
        ).reshape(-1)

        upper = np.asarray(
            problem.constraint_upper,
            dtype=float,
        ).reshape(-1)

        if not np.all(
            np.isfinite(hessian)
        ):
            raise ValueError(
                "Hessian contains non-finite values"
            )

        if not np.all(
            np.isfinite(gradient)
        ):
            raise ValueError(
                "gradient contains non-finite values"
            )

        if not np.all(
            np.isfinite(
                constraint_matrix
            )
        ):
            raise ValueError(
                "constraint matrix contains "
                "non-finite values"
            )

        if np.any(
            np.isnan(lower)
        ):
            raise ValueError(
                "lower bounds contain NaN"
            )

        if np.any(
            np.isnan(upper)
        ):
            raise ValueError(
                "upper bounds contain NaN"
            )

        if np.any(
            lower > upper
        ):
            raise ValueError(
                "lower bound exceeds upper bound"
            )

        P = sparse.csc_matrix(
            np.triu(hessian)
        )

        A = sparse.csc_matrix(
            constraint_matrix
        )

    except Exception as exc:

        return _failure_result(
            problem=problem,
            status="INVALID_PROBLEM",
            status_value=None,
            reason=(
                "solver data preparation failed: "
                f"{exc}"
            ),
        )

    # --------------------------------------------------
    # Setup and solve.
    # --------------------------------------------------

    try:

        solver = osqp.OSQP()

        solver.setup(
            P=P,
            q=gradient,
            A=A,
            l=lower,
            u=upper,
            eps_abs=float(
                settings.absolute_tolerance
            ),
            eps_rel=float(
                settings.relative_tolerance
            ),
            max_iter=int(
                settings.maximum_iterations
            ),
            verbose=bool(
                settings.verbose
            ),
        )

        result = solver.solve()

    except Exception as exc:

        return _failure_result(
            problem=problem,
            status="BACKEND_ERROR",
            status_value=None,
            reason=(
                "OSQP setup/solve failed: "
                f"{exc}"
            ),
        )

    # --------------------------------------------------
    # Extract solver diagnostics.
    # --------------------------------------------------

    info = getattr(
        result,
        "info",
        None,
    )

    if info is None:

        return _failure_result(
            problem=problem,
            status="INVALID_RESULT",
            status_value=None,
            reason="OSQP result has no info block",
        )

    status = str(
        _info_attribute(
            info,
            "status",
        )
    ).strip()

    status_value = _safe_int(
        _info_attribute(
            info,
            "status_val",
        )
    )

    objective_value = _safe_float(
        _info_attribute(
            info,
            "obj_val",
        )
    )

    iteration_count = _safe_int(
        _info_attribute(
            info,
            "iter",
        )
    )

    # Newer OSQP uses prim_res / dual_res.
    # Older versions used pri_res / dua_res.
    primal_residual = _safe_float(
        _info_attribute(
            info,
            "prim_res",
            "pri_res",
        )
    )

    dual_residual = _safe_float(
        _info_attribute(
            info,
            "dual_res",
            "dua_res",
        )
    )

    solve_time_sec = _safe_float(
        _info_attribute(
            info,
            "solve_time",
        )
    )

    run_time_sec = _safe_float(
        _info_attribute(
            info,
            "run_time",
        )
    )

    # --------------------------------------------------
    # Fail closed unless solver explicitly reports
    # exact "solved".
    # --------------------------------------------------

    normalized_status = (
        status.lower()
    )

    if normalized_status != "solved":

        return _failure_result(
            problem=problem,
            status=status,
            status_value=status_value,
            reason=(
                "solver status is not exact "
                "'solved'"
            ),
            objective_value=(
                objective_value
            ),
            iteration_count=(
                iteration_count
            ),
            primal_residual=(
                primal_residual
            ),
            dual_residual=(
                dual_residual
            ),
            solve_time_sec=(
                solve_time_sec
            ),
            run_time_sec=(
                run_time_sec
            ),
        )

    # --------------------------------------------------
    # Validate primal solution.
    # --------------------------------------------------

    raw_solution = getattr(
        result,
        "x",
        None,
    )

    if raw_solution is None:

        return _failure_result(
            problem=problem,
            status=status,
            status_value=status_value,
            reason="solver returned no primal solution",
            objective_value=(
                objective_value
            ),
            iteration_count=(
                iteration_count
            ),
            primal_residual=(
                primal_residual
            ),
            dual_residual=(
                dual_residual
            ),
            solve_time_sec=(
                solve_time_sec
            ),
            run_time_sec=(
                run_time_sec
            ),
        )

    solution = np.asarray(
        raw_solution,
        dtype=float,
    ).reshape(-1)

    if solution.shape != (
        decision_dim,
    ):

        return _failure_result(
            problem=problem,
            status=status,
            status_value=status_value,
            reason=(
                "solver primal solution "
                "dimension mismatch"
            ),
            objective_value=(
                objective_value
            ),
            iteration_count=(
                iteration_count
            ),
            primal_residual=(
                primal_residual
            ),
            dual_residual=(
                dual_residual
            ),
            solve_time_sec=(
                solve_time_sec
            ),
            run_time_sec=(
                run_time_sec
            ),
        )

    if not np.all(
        np.isfinite(solution)
    ):

        return _failure_result(
            problem=problem,
            status=status,
            status_value=status_value,
            reason=(
                "solver primal solution "
                "contains non-finite values"
            ),
            objective_value=(
                objective_value
            ),
            iteration_count=(
                iteration_count
            ),
            primal_residual=(
                primal_residual
            ),
            dual_residual=(
                dual_residual
            ),
            solve_time_sec=(
                solve_time_sec
            ),
            run_time_sec=(
                run_time_sec
            ),
        )

    # --------------------------------------------------
    # Split canonical WBC decision vector.
    # --------------------------------------------------

    acceleration_start = 0

    acceleration_end = (
        GENERALIZED_ACCELERATION_DIM
    )

    torque_start = (
        acceleration_end
    )

    torque_end = (
        torque_start
        + ACTUATED_TORQUE_DIM
    )

    wrench_start = (
        torque_end
    )

    wrench_end = (
        wrench_start
        + int(
            problem.contact_wrench_dim
        )
    )

    generalized_acceleration = (
        solution[
            acceleration_start:
            acceleration_end
        ].copy()
    )

    actuator_torque = (
        solution[
            torque_start:
            torque_end
        ].copy()
    )

    contact_wrench = (
        solution[
            wrench_start:
            wrench_end
        ].copy()
    )

    if generalized_acceleration.shape != (
        31,
    ):
        return _failure_result(
            problem=problem,
            status=status,
            status_value=status_value,
            reason=(
                "generalized acceleration "
                "slice mismatch"
            ),
        )

    if actuator_torque.shape != (
        23,
    ):
        return _failure_result(
            problem=problem,
            status=status,
            status_value=status_value,
            reason="torque slice mismatch",
        )

    if contact_wrench.shape != (
        int(
            problem.contact_wrench_dim
        ),
    ):
        return _failure_result(
            problem=problem,
            status=status,
            status_value=status_value,
            reason="contact wrench slice mismatch",
        )

    return WbcQpSolveResult(
        accepted=True,

        backend="OSQP",
        status=status,
        status_value=status_value,

        objective_value=objective_value,
        iteration_count=iteration_count,

        primal_residual=primal_residual,
        dual_residual=dual_residual,

        solve_time_sec=solve_time_sec,
        run_time_sec=run_time_sec,

        decision_dim=decision_dim,
        contact_wrench_dim=int(
            problem.contact_wrench_dim
        ),

        primal_solution=(
            solution.copy()
        ),

        generalized_acceleration=(
            generalized_acceleration
        ),

        actuator_torque=(
            actuator_torque
        ),

        contact_wrench=(
            contact_wrench
        ),

        reason="OK",
    )
