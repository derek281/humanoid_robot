"""
ASIMOV v1 persistent WBC OSQP workspace.

Layer 05-05.11

Purpose:

- configure one OSQP workspace,
- preserve fixed sparse structure,
- update QP numerical values without repeated setup,
- reuse the previous solver state for subsequent solves,
- validate every solver result,
- fail closed on incompatible problems or solver failures.

Decision vector:

    x = [vdot, tau, lambda]

Dimensions:

    vdot   = 31
    tau    = 23
    lambda = 0 / 6 / 12

This module performs numerical optimization only.
It creates no middleware node and no physical command output.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np


GENERALIZED_ACCELERATION_DIM = 31
ACTUATED_TORQUE_DIM = 23


@dataclass(frozen=True)
class WbcRuntimeWorkspaceSettings:

    absolute_tolerance: float = 1.0e-5
    relative_tolerance: float = 1.0e-5
    maximum_iterations: int = 4000
    verbose: bool = False


@dataclass(frozen=True)
class WbcRuntimeWorkspaceResult:

    accepted: bool

    status: str
    status_value: Optional[int]
    reason: str

    decision_dim: int
    contact_wrench_dim: int

    primal_solution: Optional[np.ndarray]
    generalized_acceleration: Optional[np.ndarray]
    actuator_torque: Optional[np.ndarray]
    contact_wrench: Optional[np.ndarray]

    iteration_count: Optional[int]

    setup_time_sec: Optional[float]
    update_time_sec: Optional[float]
    solve_time_sec: Optional[float]
    run_time_sec: Optional[float]

    setup_count: int
    update_count: int
    solve_count: int


def _safe_float(value) -> Optional[float]:

    if value is None:
        return None

    try:
        result = float(value)
    except (
        TypeError,
        ValueError,
    ):
        return None

    if not np.isfinite(result):
        return None

    return result


def _safe_int(value) -> Optional[int]:

    if value is None:
        return None

    try:
        return int(value)
    except (
        TypeError,
        ValueError,
    ):
        return None


def _info_value(
    info,
    name: str,
):

    if info is None:
        return None

    return getattr(
        info,
        name,
        None,
    )


def _validate_settings(
    settings: WbcRuntimeWorkspaceSettings,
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


def _validate_problem(problem) -> None:

    decision_dim = int(
        problem.decision_dim
    )

    contact_dim = int(
        problem.contact_wrench_dim
    )

    expected_decision_dim = (
        GENERALIZED_ACCELERATION_DIM
        + ACTUATED_TORQUE_DIM
        + contact_dim
    )

    if contact_dim not in (
        0,
        6,
        12,
    ):
        raise ValueError(
            "unsupported contact wrench dimension"
        )

    if decision_dim != expected_decision_dim:
        raise ValueError(
            "decision dimension mismatch"
        )

    if problem.hessian.shape != (
        decision_dim,
        decision_dim,
    ):
        raise ValueError(
            "Hessian dimension mismatch"
        )

    if problem.gradient.shape != (
        decision_dim,
    ):
        raise ValueError(
            "gradient dimension mismatch"
        )

    constraint_rows = int(
        problem.constraint_matrix.shape[0]
    )

    if problem.constraint_matrix.shape[1] != (
        decision_dim
    ):
        raise ValueError(
            "constraint matrix dimension mismatch"
        )

    if problem.constraint_lower.shape != (
        constraint_rows,
    ):
        raise ValueError(
            "lower-bound dimension mismatch"
        )

    if problem.constraint_upper.shape != (
        constraint_rows,
    ):
        raise ValueError(
            "upper-bound dimension mismatch"
        )

    if not np.all(
        np.isfinite(
            problem.hessian
        )
    ):
        raise ValueError(
            "Hessian contains non-finite values"
        )

    if not np.all(
        np.isfinite(
            problem.gradient
        )
    ):
        raise ValueError(
            "gradient contains non-finite values"
        )

    if not np.all(
        np.isfinite(
            problem.constraint_matrix
        )
    ):
        raise ValueError(
            "constraint matrix contains "
            "non-finite values"
        )

    if np.any(
        np.isnan(
            problem.constraint_lower
        )
    ):
        raise ValueError(
            "lower bounds contain NaN"
        )

    if np.any(
        np.isnan(
            problem.constraint_upper
        )
    ):
        raise ValueError(
            "upper bounds contain NaN"
        )

    if np.any(
        problem.constraint_lower
        > problem.constraint_upper
    ):
        raise ValueError(
            "lower bound exceeds upper bound"
        )


def _pack_upper_triangle(
    matrix: np.ndarray,
) -> np.ndarray:
    """
    Pack upper-triangular values in CSC column order.

    Column 0:
        H[0,0]

    Column 1:
        H[0,1], H[1,1]

    Column 2:
        H[0,2], H[1,2], H[2,2]

    etc.
    """

    matrix = np.asarray(
        matrix,
        dtype=float,
    )

    n = int(
        matrix.shape[0]
    )

    values = []

    for column in range(n):

        values.extend(
            matrix[
                0:column + 1,
                column
            ]
        )

    return np.asarray(
        values,
        dtype=float,
    )


def _make_full_upper_csc(
    matrix: np.ndarray,
):
    """
    Construct fixed upper-triangular CSC structure.

    Explicit zeros remain structurally present.
    """

    from scipy import sparse

    matrix = np.asarray(
        matrix,
        dtype=float,
    )

    n = int(
        matrix.shape[0]
    )

    data = _pack_upper_triangle(
        matrix
    )

    indices_parts = []

    indptr = np.zeros(
        n + 1,
        dtype=np.int32,
    )

    offset = 0

    for column in range(n):

        column_rows = np.arange(
            column + 1,
            dtype=np.int32,
        )

        indices_parts.append(
            column_rows
        )

        offset += (
            column + 1
        )

        indptr[
            column + 1
        ] = offset

    indices = np.concatenate(
        indices_parts
    )

    return sparse.csc_matrix(
        (
            data,
            indices,
            indptr,
        ),
        shape=(
            n,
            n,
        ),
    )


def _pack_full_matrix(
    matrix: np.ndarray,
) -> np.ndarray:
    """
    Pack a complete matrix in CSC column order.
    """

    return np.asarray(
        matrix,
        dtype=float,
    ).reshape(
        -1,
        order="F",
    )


def _make_full_csc(
    matrix: np.ndarray,
):
    """
    Construct a complete fixed-pattern CSC matrix.

    All matrix locations are structurally represented,
    including numerical zeros.
    """

    from scipy import sparse

    matrix = np.asarray(
        matrix,
        dtype=float,
    )

    rows = int(
        matrix.shape[0]
    )

    columns = int(
        matrix.shape[1]
    )

    data = _pack_full_matrix(
        matrix
    )

    indices = np.tile(
        np.arange(
            rows,
            dtype=np.int32,
        ),
        columns,
    )

    indptr = (
        np.arange(
            columns + 1,
            dtype=np.int32,
        )
        * rows
    )

    return sparse.csc_matrix(
        (
            data,
            indices,
            indptr,
        ),
        shape=(
            rows,
            columns,
        ),
    )


class WbcQpRuntimeWorkspace:
    """
    Persistent fixed-dimension OSQP WBC workspace.

    One instance is associated with one:

        contact_wrench_dim
        decision_dim
        constraint row count

    Contact-mode dimension changes require a separate
    workspace instance.
    """

    def __init__(
        self,
        problem,
        *,
        settings: Optional[
            WbcRuntimeWorkspaceSettings
        ] = None,
    ) -> None:

        if settings is None:
            settings = (
                WbcRuntimeWorkspaceSettings()
            )

        _validate_settings(
            settings
        )

        _validate_problem(
            problem
        )

        try:
            import osqp
        except ImportError as exc:
            raise RuntimeError(
                "OSQP backend unavailable"
            ) from exc

        self._settings = settings

        self._decision_dim = int(
            problem.decision_dim
        )

        self._contact_wrench_dim = int(
            problem.contact_wrench_dim
        )

        self._constraint_rows = int(
            problem.constraint_matrix.shape[0]
        )

        self._setup_count = 0
        self._update_count = 0
        self._solve_count = 0

        P = _make_full_upper_csc(
            problem.hessian
        )

        A = _make_full_csc(
            problem.constraint_matrix
        )

        self._solver = osqp.OSQP()

        self._solver.setup(
            P=P,
            q=np.asarray(
                problem.gradient,
                dtype=float,
            ),
            A=A,
            l=np.asarray(
                problem.constraint_lower,
                dtype=float,
            ),
            u=np.asarray(
                problem.constraint_upper,
                dtype=float,
            ),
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

        self._setup_count += 1

    @property
    def decision_dim(self) -> int:

        return self._decision_dim

    @property
    def contact_wrench_dim(self) -> int:

        return self._contact_wrench_dim

    @property
    def constraint_rows(self) -> int:

        return self._constraint_rows

    @property
    def setup_count(self) -> int:

        return self._setup_count

    @property
    def update_count(self) -> int:

        return self._update_count

    @property
    def solve_count(self) -> int:

        return self._solve_count

    def _failure(
        self,
        *,
        status: str,
        reason: str,
        status_value: Optional[int] = None,
        iteration_count: Optional[int] = None,
        setup_time_sec: Optional[float] = None,
        update_time_sec: Optional[float] = None,
        solve_time_sec: Optional[float] = None,
        run_time_sec: Optional[float] = None,
    ) -> WbcRuntimeWorkspaceResult:

        return WbcRuntimeWorkspaceResult(
            accepted=False,

            status=status,
            status_value=status_value,
            reason=reason,

            decision_dim=self._decision_dim,
            contact_wrench_dim=(
                self._contact_wrench_dim
            ),

            primal_solution=None,
            generalized_acceleration=None,
            actuator_torque=None,
            contact_wrench=None,

            iteration_count=iteration_count,

            setup_time_sec=setup_time_sec,
            update_time_sec=update_time_sec,
            solve_time_sec=solve_time_sec,
            run_time_sec=run_time_sec,

            setup_count=self._setup_count,
            update_count=self._update_count,
            solve_count=self._solve_count,
        )

    def _compatible(
        self,
        problem,
    ) -> bool:

        if int(
            problem.decision_dim
        ) != self._decision_dim:
            return False

        if int(
            problem.contact_wrench_dim
        ) != self._contact_wrench_dim:
            return False

        if problem.constraint_matrix.shape != (
            self._constraint_rows,
            self._decision_dim,
        ):
            return False

        return True

    def update_and_solve(
        self,
        problem,
    ) -> WbcRuntimeWorkspaceResult:

        try:
            _validate_problem(
                problem
            )
        except ValueError as exc:

            return self._failure(
                status="INVALID_PROBLEM",
                reason=str(exc),
            )

        if not self._compatible(
            problem
        ):
            return self._failure(
                status="INCOMPATIBLE_PROBLEM",
                reason=(
                    "runtime workspace dimensions "
                    "do not match problem"
                ),
            )

        Px = _pack_upper_triangle(
            problem.hessian
        )

        Ax = _pack_full_matrix(
            problem.constraint_matrix
        )

        q = np.asarray(
            problem.gradient,
            dtype=float,
        )

        lower = np.asarray(
            problem.constraint_lower,
            dtype=float,
        )

        upper = np.asarray(
            problem.constraint_upper,
            dtype=float,
        )

        try:

            self._solver.update(
                Px=Px,
                Ax=Ax,
                q=q,
                l=lower,
                u=upper,
            )

            self._update_count += 1

        except Exception as exc:

            return self._failure(
                status="UPDATE_FAILED",
                reason=(
                    "OSQP update failed: "
                    f"{exc}"
                ),
            )

        try:

            result = self._solver.solve()

            self._solve_count += 1

        except Exception as exc:

            return self._failure(
                status="SOLVE_FAILED",
                reason=(
                    "OSQP solve failed: "
                    f"{exc}"
                ),
            )

        info = getattr(
            result,
            "info",
            None,
        )

        if info is None:

            return self._failure(
                status="INVALID_RESULT",
                reason="solver result has no info",
            )

        status = str(
            _info_value(
                info,
                "status",
            )
        ).strip()

        status_value = _safe_int(
            _info_value(
                info,
                "status_val",
            )
        )

        iteration_count = _safe_int(
            _info_value(
                info,
                "iter",
            )
        )

        setup_time_sec = _safe_float(
            _info_value(
                info,
                "setup_time",
            )
        )

        update_time_sec = _safe_float(
            _info_value(
                info,
                "update_time",
            )
        )

        solve_time_sec = _safe_float(
            _info_value(
                info,
                "solve_time",
            )
        )

        run_time_sec = _safe_float(
            _info_value(
                info,
                "run_time",
            )
        )

        if status.lower() != "solved":

            return self._failure(
                status=status,
                status_value=status_value,
                reason=(
                    "solver status is not exact "
                    "'solved'"
                ),
                iteration_count=(
                    iteration_count
                ),
                setup_time_sec=(
                    setup_time_sec
                ),
                update_time_sec=(
                    update_time_sec
                ),
                solve_time_sec=(
                    solve_time_sec
                ),
                run_time_sec=(
                    run_time_sec
                ),
            )

        raw_solution = getattr(
            result,
            "x",
            None,
        )

        if raw_solution is None:

            return self._failure(
                status=status,
                status_value=status_value,
                reason="missing primal solution",
            )

        solution = np.asarray(
            raw_solution,
            dtype=float,
        ).reshape(-1)

        if solution.shape != (
            self._decision_dim,
        ):

            return self._failure(
                status=status,
                status_value=status_value,
                reason=(
                    "primal solution dimension "
                    "mismatch"
                ),
            )

        if not np.all(
            np.isfinite(solution)
        ):

            return self._failure(
                status=status,
                status_value=status_value,
                reason=(
                    "primal solution contains "
                    "non-finite values"
                ),
            )

        acceleration = (
            solution[
                0:31
            ].copy()
        )

        torque = (
            solution[
                31:54
            ].copy()
        )

        wrench = (
            solution[
                54:
                54 + self._contact_wrench_dim
            ].copy()
        )

        return WbcRuntimeWorkspaceResult(
            accepted=True,

            status=status,
            status_value=status_value,
            reason="OK",

            decision_dim=self._decision_dim,
            contact_wrench_dim=(
                self._contact_wrench_dim
            ),

            primal_solution=(
                solution.copy()
            ),

            generalized_acceleration=(
                acceleration
            ),

            actuator_torque=(
                torque
            ),

            contact_wrench=(
                wrench
            ),

            iteration_count=iteration_count,

            setup_time_sec=setup_time_sec,
            update_time_sec=update_time_sec,
            solve_time_sec=solve_time_sec,
            run_time_sec=run_time_sec,

            setup_count=self._setup_count,
            update_count=self._update_count,
            solve_count=self._solve_count,
        )
