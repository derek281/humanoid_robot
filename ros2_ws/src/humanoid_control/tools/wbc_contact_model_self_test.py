#!/usr/bin/env python3

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np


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

from humanoid_control.wbc_contact_model import (
    CONTACT_DOUBLE,
    CONTACT_FLIGHT,
    CONTACT_LEFT,
    CONTACT_RIGHT,
    WbcContactModel,
)


def require(
    condition: bool,
    message: str,
) -> None:

    if not condition:

        raise RuntimeError(
            message
        )


def main() -> None:

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mapping",
        required=True,
    )

    parser.add_argument(
        "--joint-map",
        required=True,
    )

    parser.add_argument(
        "--model-file",
        required=True,
    )

    args = parser.parse_args()

    backend = (
        WbcPinocchioBackend(
            mapping_path=args.mapping,
            joint_map_path=args.joint_map,
            mjcf_path=args.model_file,
        )
    )

    contact_model = (
        WbcContactModel(
            backend
        )
    )

    q, v_zero = (
        backend.pack_state(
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
    )

    #
    # LEFT SUPPORT
    #
    left = (
        contact_model.compute(
            q=q,
            v=v_zero,
            mode=CONTACT_LEFT,
            left_contact=True,
            right_contact=False,
        )
    )

    require(
        left.jacobian.shape
        == (
            6,
            31,
        ),
        (
            "LEFT contact Jacobian "
            "shape != (6,31)"
        ),
    )

    require(
        left.active_contacts
        == [
            "left_foot",
        ],
        "LEFT active contact incorrect",
    )

    require(
        left.jacobian_rank > 0,
        "LEFT contact Jacobian rank is zero",
    )

    require(
        left.velocity_residual_norm
        <= 1.0e-12,
        (
            "LEFT zero-state residual "
            "is not zero"
        ),
    )

    print(
        (
            "LEFT SUPPORT: PASS "
            f"shape={left.jacobian.shape} "
            f"rank={left.jacobian_rank} "
            "residual="
            f"{left.velocity_residual_norm:.3e}"
        )
    )

    #
    # RIGHT SUPPORT
    #
    right = (
        contact_model.compute(
            q=q,
            v=v_zero,
            mode=CONTACT_RIGHT,
            left_contact=False,
            right_contact=True,
        )
    )

    require(
        right.jacobian.shape
        == (
            6,
            31,
        ),
        (
            "RIGHT contact Jacobian "
            "shape != (6,31)"
        ),
    )

    require(
        right.active_contacts
        == [
            "right_foot",
        ],
        "RIGHT active contact incorrect",
    )

    require(
        right.jacobian_rank > 0,
        "RIGHT contact Jacobian rank is zero",
    )

    require(
        right.velocity_residual_norm
        <= 1.0e-12,
        (
            "RIGHT zero-state residual "
            "is not zero"
        ),
    )

    print(
        (
            "RIGHT SUPPORT: PASS "
            f"shape={right.jacobian.shape} "
            f"rank={right.jacobian_rank} "
            "residual="
            f"{right.velocity_residual_norm:.3e}"
        )
    )

    #
    # DOUBLE SUPPORT
    #
    double = (
        contact_model.compute(
            q=q,
            v=v_zero,
            mode=CONTACT_DOUBLE,
            left_contact=True,
            right_contact=True,
        )
    )

    require(
        double.jacobian.shape
        == (
            12,
            31,
        ),
        (
            "DOUBLE contact Jacobian "
            "shape != (12,31)"
        ),
    )

    require(
        double.active_contacts
        == [
            "left_foot",
            "right_foot",
        ],
        (
            "DOUBLE active contact "
            "order incorrect"
        ),
    )

    require(
        double.jacobian_rank > 0,
        (
            "DOUBLE contact Jacobian "
            "rank is zero"
        ),
    )

    require(
        double.velocity_residual_norm
        <= 1.0e-12,
        (
            "DOUBLE zero-state residual "
            "is not zero"
        ),
    )

    print(
        (
            "DOUBLE SUPPORT: PASS "
            f"shape={double.jacobian.shape} "
            f"rank={double.jacobian_rank} "
            "residual="
            f"{double.velocity_residual_norm:.3e}"
        )
    )

    #
    # Verify stacking order.
    #
    require(
        np.allclose(
            double.jacobian[
                0:6,
                :
            ],
            left.jacobian,
            atol=1.0e-12,
            rtol=0.0,
        ),
        (
            "DOUBLE first block does "
            "not equal LEFT Jacobian"
        ),
    )

    require(
        np.allclose(
            double.jacobian[
                6:12,
                :
            ],
            right.jacobian,
            atol=1.0e-12,
            rtol=0.0,
        ),
        (
            "DOUBLE second block does "
            "not equal RIGHT Jacobian"
        ),
    )

    print(
        "DOUBLE SUPPORT STACK ORDER: PASS"
    )

    #
    # FLIGHT
    #
    flight = (
        contact_model.compute(
            q=q,
            v=v_zero,
            mode=CONTACT_FLIGHT,
            left_contact=False,
            right_contact=False,
        )
    )

    require(
        flight.jacobian.shape
        == (
            0,
            31,
        ),
        (
            "FLIGHT Jacobian "
            "shape != (0,31)"
        ),
    )

    require(
        len(
            flight.active_contacts
        ) == 0,
        (
            "FLIGHT unexpectedly has "
            "active contacts"
        ),
    )

    require(
        flight.jacobian_rank == 0,
        (
            "FLIGHT contact rank "
            "is not zero"
        ),
    )

    require(
        flight.velocity_residual.shape
        == (
            0,
        ),
        (
            "FLIGHT residual shape "
            "is not zero-length"
        ),
    )

    print(
        "FLIGHT MODE: PASS shape=(0,31)"
    )

    #
    # Contact flags must agree
    # with support mode.
    #
    mismatch_rejected = False

    try:

        contact_model.compute(
            q=q,
            v=v_zero,
            mode=CONTACT_LEFT,
            left_contact=False,
            right_contact=True,
        )

    except ValueError:

        mismatch_rejected = True

    require(
        mismatch_rejected,
        (
            "inconsistent contact flags "
            "were not rejected"
        ),
    )

    print(
        "CONTACT MODE/FLAG CONSISTENCY: PASS"
    )

    #
    # Demonstrate that Jc*v detects
    # kinematic motion of a contact frame.
    #
    v_motion = np.array(
        v_zero,
        dtype=float,
        copy=True,
    )

    #
    # Add deterministic floating-base
    # translational velocity.
    #
    v_motion[0] = 0.10

    moving_left = (
        contact_model.compute(
            q=q,
            v=v_motion,
            mode=CONTACT_LEFT,
            left_contact=True,
            right_contact=False,
        )
    )

    require(
        moving_left.velocity_residual_norm
        > 1.0e-8,
        (
            "contact residual failed "
            "to detect base motion"
        ),
    )

    print(
        (
            "CONTACT VELOCITY RESIDUAL "
            "SENSITIVITY: PASS "
            "residual="
            f"{moving_left.velocity_residual_norm:.6e}"
        )
    )

    #
    # No contact model should ever
    # produce actuator torque.
    #
    forbidden_attributes = (
        "effort",
        "torque",
        "command",
        "lambda_solution",
    )

    for attribute in forbidden_attributes:

        require(
            not hasattr(
                moving_left,
                attribute,
            ),
            (
                "contact result unexpectedly "
                "contains control authority: "
                f"{attribute}"
            ),
        )

    print(
        "CONTACT MODEL CONTROL AUTHORITY: NONE"
    )

    print()
    print(
        "=================================================="
    )
    print(
        (
            "LAYER 05-05.05 "
            "CONTACT MODEL SELF-TEST: PASS"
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
                "LAYER 05-05.05 "
                "CONTACT MODEL "
                f"SELF-TEST: FAIL: {exc}"
            ),
            file=sys.stderr,
        )

        sys.exit(1)
