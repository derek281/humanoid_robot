
#!/usr/bin/env python3

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence

import numpy as np


CONTACT_LEFT = "LEFT"
CONTACT_RIGHT = "RIGHT"
CONTACT_DOUBLE = "DOUBLE"
CONTACT_FLIGHT = "FLIGHT"

VALID_CONTACT_MODES = {
    CONTACT_LEFT,
    CONTACT_RIGHT,
    CONTACT_DOUBLE,
    CONTACT_FLIGHT,
}


@dataclass(frozen=True)
class ContactKinematics:
    """Read-only active-contact kinematic result."""

    mode: str

    active_contacts: List[str]

    jacobian: np.ndarray

    velocity_residual: np.ndarray

    velocity_residual_norm: float

    jacobian_rank: int


class WbcContactModel:
    """Build active rigid-contact Jacobians for ASIMOV v1."""

    def __init__(
        self,
        backend,
    ) -> None:

        self.backend = backend

        if int(
            self.backend.model.nv
        ) != 31:

            raise RuntimeError(
                (
                    "contact model requires "
                    "reduced WBC nv=31, got "
                    f"{self.backend.model.nv}"
                )
            )

        task_frames = (
            self.backend.task_frame_names()
        )

        required = {
            "left_foot",
            "right_foot",
        }

        missing = (
            required
            - set(task_frames.keys())
        )

        if missing:

            raise RuntimeError(
                (
                    "backend is missing "
                    "required foot task frames: "
                    f"{sorted(missing)}"
                )
            )

        self.left_foot_frame = str(
            task_frames[
                "left_foot"
            ]
        )

        self.right_foot_frame = str(
            task_frames[
                "right_foot"
            ]
        )

        if (
            self.left_foot_frame
            == self.right_foot_frame
        ):

            raise RuntimeError(
                (
                    "left and right contact "
                    "frames are identical"
                )
            )

    @staticmethod
    def validate_mode(
        mode: str,
    ) -> str:

        normalized = str(
            mode
        ).strip().upper()

        if normalized not in (
            VALID_CONTACT_MODES
        ):

            raise ValueError(
                (
                    "unsupported WBC contact mode: "
                    f"{mode}"
                )
            )

        return normalized

    @staticmethod
    def validate_contact_flags(
        mode: str,
        left_contact: bool,
        right_contact: bool,
    ) -> None:

        mode = (
            WbcContactModel
            .validate_mode(mode)
        )

        left_contact = bool(
            left_contact
        )

        right_contact = bool(
            right_contact
        )

        if mode == CONTACT_LEFT:

            if not (
                left_contact
                and not right_contact
            ):

                raise ValueError(
                    (
                        "LEFT support requires "
                        "left=true right=false"
                    )
                )

        elif mode == CONTACT_RIGHT:

            if not (
                right_contact
                and not left_contact
            ):

                raise ValueError(
                    (
                        "RIGHT support requires "
                        "left=false right=true"
                    )
                )

        elif mode == CONTACT_DOUBLE:

            if not (
                left_contact
                and right_contact
            ):

                raise ValueError(
                    (
                        "DOUBLE support requires "
                        "left=true right=true"
                    )
                )

        elif mode == CONTACT_FLIGHT:

            if (
                left_contact
                or right_contact
            ):

                raise ValueError(
                    (
                        "FLIGHT requires "
                        "left=false right=false"
                    )
                )

    def active_contact_names(
        self,
        mode: str,
    ) -> List[str]:

        mode = (
            self.validate_mode(
                mode
            )
        )

        if mode == CONTACT_LEFT:

            return [
                "left_foot",
            ]

        if mode == CONTACT_RIGHT:

            return [
                "right_foot",
            ]

        if mode == CONTACT_DOUBLE:

            return [
                "left_foot",
                "right_foot",
            ]

        return []

    def frame_name(
        self,
        contact_name: str,
    ) -> str:

        if contact_name == "left_foot":

            return (
                self.left_foot_frame
            )

        if contact_name == "right_foot":

            return (
                self.right_foot_frame
            )

        raise ValueError(
            (
                "unknown contact name: "
                f"{contact_name}"
            )
        )

    def single_contact_jacobian(
        self,
        q: np.ndarray,
        contact_name: str,
    ) -> np.ndarray:

        frame_name = (
            self.frame_name(
                contact_name
            )
        )

        jacobian = (
            self.backend.frame_jacobian(
                q,
                frame_name,
            )
        )

        jacobian = np.asarray(
            jacobian,
            dtype=float,
        )

        if jacobian.shape != (
            6,
            31,
        ):

            raise RuntimeError(
                (
                    f"{contact_name} Jacobian "
                    f"shape is {jacobian.shape}, "
                    "expected (6,31)"
                )
            )

        if not np.all(
            np.isfinite(
                jacobian
            )
        ):

            raise RuntimeError(
                (
                    f"{contact_name} Jacobian "
                    "contains NaN or Inf"
                )
            )

        return np.array(
            jacobian,
            dtype=float,
            copy=True,
        )

    def assemble_jacobian(
        self,
        q: np.ndarray,
        mode: str,
    ) -> np.ndarray:

        mode = (
            self.validate_mode(
                mode
            )
        )

        active = (
            self.active_contact_names(
                mode
            )
        )

        if not active:

            return np.zeros(
                (
                    0,
                    31,
                ),
                dtype=float,
            )

        blocks = [
            self.single_contact_jacobian(
                q,
                name,
            )
            for name in active
        ]

        jacobian = np.vstack(
            blocks
        )

        expected_rows = (
            6
            * len(active)
        )

        if jacobian.shape != (
            expected_rows,
            31,
        ):

            raise RuntimeError(
                (
                    "assembled contact Jacobian "
                    f"shape is {jacobian.shape}, "
                    "expected "
                    f"({expected_rows},31)"
                )
            )

        return jacobian

    def compute(
        self,
        q: np.ndarray,
        v: np.ndarray,
        mode: str,
        left_contact: bool,
        right_contact: bool,
    ) -> ContactKinematics:

        mode = (
            self.validate_mode(
                mode
            )
        )

        self.validate_contact_flags(
            mode,
            left_contact,
            right_contact,
        )

        q = np.asarray(
            q,
            dtype=float,
        )

        v = np.asarray(
            v,
            dtype=float,
        )

        if q.shape != (
            32,
        ):

            raise ValueError(
                (
                    f"q shape is {q.shape}, "
                    "expected (32,)"
                )
            )

        if v.shape != (
            31,
        ):

            raise ValueError(
                (
                    f"v shape is {v.shape}, "
                    "expected (31,)"
                )
            )

        if not (
            np.all(
                np.isfinite(q)
            )
            and np.all(
                np.isfinite(v)
            )
        ):

            raise ValueError(
                "q or v contains NaN/Inf"
            )

        active = (
            self.active_contact_names(
                mode
            )
        )

        jacobian = (
            self.assemble_jacobian(
                q,
                mode,
            )
        )

        residual = (
            jacobian
            @ v
        )

        if residual.shape != (
            jacobian.shape[0],
        ):

            raise RuntimeError(
                (
                    "contact velocity residual "
                    "has invalid shape"
                )
            )

        if not np.all(
            np.isfinite(
                residual
            )
        ):

            raise RuntimeError(
                (
                    "contact velocity residual "
                    "contains NaN/Inf"
                )
            )

        if jacobian.shape[0] == 0:

            rank = 0

        else:

            rank = int(
                np.linalg.matrix_rank(
                    jacobian
                )
            )

        residual_norm = float(
            np.linalg.norm(
                residual
            )
        )

        return ContactKinematics(
            mode=mode,
            active_contacts=active,
            jacobian=jacobian,
            velocity_residual=residual,
            velocity_residual_norm=
                residual_norm,
            jacobian_rank=rank,
        )

    def summary(
        self,
        result: ContactKinematics,
    ) -> Dict[str, object]:

        return {
            "contact_mode":
                result.mode,

            "active_contacts":
                list(
                    result.active_contacts
                ),

            "contact_count":
                len(
                    result.active_contacts
                ),

            "jacobian_rows":
                int(
                    result.jacobian.shape[0]
                ),

            "jacobian_columns":
                int(
                    result.jacobian.shape[1]
                ),

            "jacobian_rank":
                int(
                    result.jacobian_rank
                ),

            "velocity_residual_norm":
                float(
                    result.velocity_residual_norm
                ),
        }
