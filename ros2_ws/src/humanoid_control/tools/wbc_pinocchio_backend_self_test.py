#!/usr/bin/env python3

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pinocchio as pin


THIS_FILE = Path(__file__).resolve()

PACKAGE_ROOT = (
    THIS_FILE.parents[1]
)

if str(PACKAGE_ROOT) not in sys.path:

    sys.path.insert(
        0,
        str(PACKAGE_ROOT),
    )


from humanoid_control.wbc_pinocchio_backend import (
    WbcPinocchioBackend,
)


def assert_true(
    condition: bool,
    message: str,
) -> None:

    if not condition:

        raise RuntimeError(
            message
        )


def main() -> None:

    parser = argparse.ArgumentParser(
        description=(
            "Layer 05-05.03 "
            "Pinocchio rigid-body "
            "backend self-test"
        )
    )

    parser.add_argument(
        "--mapping",
        default=(
            "src/humanoid_control/"
            "config/"
            "asimov_v1_wbc_model_mapping.yaml"
        ),
    )

    parser.add_argument(
        "--joint-map",
        default=(
            "src/humanoid_mujoco/"
            "config/"
            "mujoco_ros_joint_map.json"
        ),
    )

    parser.add_argument(
        "--model-file",
        default=(
            "src/humanoid_mujoco/"
            "models/asimo/xmls/"
            "asimov_integration.xml"
        ),
    )

    args = parser.parse_args()

    print(
        (
            "PINOCCHIO VERSION: "
            f"{getattr(pin, '__version__', 'unknown')}"
        )
    )

    mjcf_available = (
        hasattr(
            pin,
            "buildModelFromMJCF",
        )
        or
        (
            getattr(
                pin,
                "RobotWrapper",
                None,
            )
            is not None
            and hasattr(
                pin.RobotWrapper,
                "BuildFromMJCF",
            )
        )
    )

    print(
        (
            "PINOCCHIO MJCF LOADER: "
            + (
                "AVAILABLE"
                if mjcf_available
                else "MISSING"
            )
        )
    )

    backend = WbcPinocchioBackend(
        mapping_path=args.mapping,
        joint_map_path=args.joint_map,
        mjcf_path=args.model_file,
    )

    #
    # RAW MODEL
    #
    assert_true(
        backend.full_model.nq == 34,
        (
            "raw MJCF Pinocchio "
            f"nq={backend.full_model.nq}, "
            "expected 34"
        ),
    )

    assert_true(
        backend.full_model.nv == 33,
        (
            "raw MJCF Pinocchio "
            f"nv={backend.full_model.nv}, "
            "expected 33"
        ),
    )

    print(
        (
            "RAW PINOCCHIO MODEL "
            "NQ=34 NV=33: PASS"
        )
    )

    #
    # REDUCED MODEL
    #
    assert_true(
        backend.model.nq == 32,
        (
            "reduced WBC "
            f"nq={backend.model.nq}, "
            "expected 32"
        ),
    )

    assert_true(
        backend.model.nv == 31,
        (
            "reduced WBC "
            f"nv={backend.model.nv}, "
            "expected 31"
        ),
    )

    print(
        (
            "REDUCED WBC MODEL "
            "NQ=32 NV=31: PASS"
        )
    )

    #
    # Toe reduction.
    #
    for toe_name in (
        backend.excluded_toes
    ):

        assert_true(
            not (
                backend.model
                .existJointName(
                    toe_name
                )
            ),
            (
                "toe remains in "
                "reduced model: "
                f"{toe_name}"
            ),
        )

    print(
        "PASSIVE TOE LOCK/REDUCTION: PASS"
    )

    #
    # Canonical 25-state joints.
    #
    for joint_name in (
        backend.canonical_joint_order
    ):

        assert_true(
            backend.model.existJointName(
                joint_name
            ),
            (
                "canonical joint missing "
                "from reduced Pinocchio "
                f"model: {joint_name}"
            ),
        )

    print(
        "CANONICAL 25-JOINT MODEL SET: PASS"
    )

    #
    # Build deterministic test state.
    #
    q, v = backend.pack_state(
        base_position_xyz=[
            0.0,
            0.0,
            1.0,
        ],

        base_quaternion_xyzw=[
            0.0,
            0.0,
            0.0,
            1.0,
        ],

        base_linear_velocity_xyz=[
            0.0,
            0.0,
            0.0,
        ],

        base_angular_velocity_xyz=[
            0.0,
            0.0,
            0.0,
        ],

        joint_positions=[
            0.0
        ] * 25,

        joint_velocities=[
            0.0
        ] * 25,
    )

    assert_true(
        q.shape == (
            32,
        ),
        (
            f"packed q shape "
            f"is {q.shape}, "
            "expected (32,)"
        ),
    )

    assert_true(
        v.shape == (
            31,
        ),
        (
            f"packed v shape "
            f"is {v.shape}, "
            "expected (31,)"
        ),
    )

    assert_true(
        bool(
            pin.isNormalized(
                backend.model,
                q,
            )
        ),
        (
            "packed configuration "
            "is not normalized"
        ),
    )

    print(
        (
            "CANONICAL STATE -> "
            "PINOCCHIO Q/V MAPPING: PASS"
        )
    )

    #
    # Core dynamics.
    #
    result = (
        backend.compute_dynamics(
            q,
            v,
        )
    )

    mass_matrix = result["M"]
    nonlinear = result["h"]
    com = result["com"]

    assert_true(
        mass_matrix.shape
        == (
            31,
            31,
        ),
        (
            f"M shape is "
            f"{mass_matrix.shape}, "
            "expected (31,31)"
        ),
    )

    assert_true(
        nonlinear.shape
        == (
            31,
        ),
        (
            f"h shape is "
            f"{nonlinear.shape}, "
            "expected (31,)"
        ),
    )

    assert_true(
        com.shape == (
            3,
        ),
        (
            f"COM shape is "
            f"{com.shape}, "
            "expected (3,)"
        ),
    )

    assert_true(
        np.all(
            np.isfinite(
                mass_matrix
            )
        ),
        "M contains NaN or Inf",
    )

    assert_true(
        np.all(
            np.isfinite(
                nonlinear
            )
        ),
        "h contains NaN or Inf",
    )

    assert_true(
        np.all(
            np.isfinite(
                com
            )
        ),
        "COM contains NaN or Inf",
    )

    print(
        (
            "M(q), h(q,v), COM "
            "DIMENSION/FINITE CHECK: PASS"
        )
    )

    #
    # Mass matrix symmetry.
    #
    symmetry_error = float(
        np.max(
            np.abs(
                mass_matrix
                - mass_matrix.T
            )
        )
    )

    assert_true(
        symmetry_error
        <= 1.0e-10,
        (
            "mass matrix symmetry "
            "error too large: "
            f"{symmetry_error:.6e}"
        ),
    )

    #
    # Positive definiteness.
    #
    eigenvalues = (
        np.linalg.eigvalsh(
            mass_matrix
        )
    )

    min_eigenvalue = float(
        np.min(
            eigenvalues
        )
    )

    assert_true(
        min_eigenvalue
        > 1.0e-10,
        (
            "mass matrix is not "
            "positive definite; "
            "minimum eigenvalue="
            f"{min_eigenvalue:.6e}"
        ),
    )

    print(
        (
            "MASS MATRIX SYMMETRY: PASS "
            "(max error="
            f"{symmetry_error:.3e})"
        )
    )

    print(
        (
            "MASS MATRIX POSITIVE "
            "DEFINITE: PASS "
            "(min eigenvalue="
            f"{min_eigenvalue:.3e})"
        )
    )

    #
    # Independent dynamics consistency:
    #
    # RNEA(q,0,0)
    #
    # must equal
    #
    # nonLinearEffects(q,0)
    #
    # for the zero-velocity case.
    #
    zero = np.zeros(
        backend.model.nv,
        dtype=float,
    )

    rnea_gravity = np.array(
        pin.rnea(
            backend.model,
            backend.data,
            q,
            zero,
            zero,
        ),
        dtype=float,
        copy=True,
    ).reshape(-1)

    h_zero = np.array(
        pin.nonLinearEffects(
            backend.model,
            backend.data,
            q,
            zero,
        ),
        dtype=float,
        copy=True,
    ).reshape(-1)

    rnea_error = float(
        np.max(
            np.abs(
                rnea_gravity
                - h_zero
            )
        )
    )

    assert_true(
        rnea_error
        <= 1.0e-9,
        (
            "RNEA / "
            "nonLinearEffects "
            "consistency error "
            "too large: "
            f"{rnea_error:.6e}"
        ),
    )

    print(
        (
            "RNEA vs h(q,0) "
            "CONSISTENCY: PASS "
            "(max error="
            f"{rnea_error:.3e})"
        )
    )

    #
    # Task frames.
    #
    task_frames = (
        backend.task_frame_names()
    )

    for (
        task_name,
        frame_name,
    ) in task_frames.items():

        jacobian = (
            backend.frame_jacobian(
                q,
                frame_name,
            )
        )

        assert_true(
            jacobian.shape
            == (
                6,
                31,
            ),
            (
                f"{task_name} "
                "Jacobian shape is "
                f"{jacobian.shape}, "
                "expected (6,31)"
            ),
        )

        assert_true(
            np.all(
                np.isfinite(
                    jacobian
                )
            ),
            (
                f"{task_name} "
                "Jacobian contains "
                "NaN or Inf"
            ),
        )

        jacobian_norm = float(
            np.linalg.norm(
                jacobian
            )
        )

        assert_true(
            jacobian_norm
            > 1.0e-12,
            (
                f"{task_name} "
                "Jacobian is "
                "unexpectedly zero"
            ),
        )

        print(
            (
                "FRAME JACOBIAN "
                f"{task_name}: PASS "
                f"frame={frame_name} "
                "norm="
                f"{jacobian_norm:.3e}"
            )
        )

    #
    # Validate positive physical mass.
    #
    total_mass = float(
        sum(
            float(
                inertia.mass
            )
            for inertia
            in backend.model.inertias
        )
    )

    assert_true(
        (
            np.isfinite(
                total_mass
            )
            and total_mass > 0.0
        ),
        (
            "reduced model total "
            "mass is invalid: "
            f"{total_mass}"
        ),
    )

    print(
        (
            "REDUCED MODEL TOTAL MASS: PASS "
            f"({total_mass:.6f} kg)"
        )
    )

    print(
        (
            "CENTER OF MASS: "
            f"[{com[0]:.6f}, "
            f"{com[1]:.6f}, "
            f"{com[2]:.6f}]"
        )
    )

    print()

    print(
        "=================================================="
    )

    print(
        (
            "LAYER 05-05.03 "
            "PINOCCHIO BACKEND SELF-TEST: PASS"
        )
    )

    print(
        "=================================================="
    )


if __name__ == "__main__":

    try:

        main()

    except Exception as exc:

        print(
            (
                "LAYER 05-05.03 "
                "PINOCCHIO BACKEND "
                f"SELF-TEST: FAIL: {exc}"
            ),
            file=sys.stderr,
        )

        sys.exit(1)
