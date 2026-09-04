#!/usr/bin/env python3

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Sequence, Tuple

import numpy as np
import pinocchio as pin
import yaml


class WbcPinocchioBackend:
    """Read-only rigid-body backend for ASIMOV v1 Layer 05-05."""

    def __init__(
        self,
        mapping_path: str,
        joint_map_path: str,
        mjcf_path: str,
    ) -> None:

        self.mapping_path = (
            Path(mapping_path)
            .expanduser()
            .resolve()
        )

        self.joint_map_path = (
            Path(joint_map_path)
            .expanduser()
            .resolve()
        )

        self.mjcf_path = (
            Path(mjcf_path)
            .expanduser()
            .resolve()
        )

        self._require_file(
            self.mapping_path
        )

        self._require_file(
            self.joint_map_path
        )

        self._require_file(
            self.mjcf_path
        )

        with self.mapping_path.open(
            "r",
            encoding="utf-8",
        ) as handle:

            self.mapping = (
                yaml.safe_load(handle)[
                    "wbc_model_mapping"
                ]
            )

        with self.joint_map_path.open(
            "r",
            encoding="utf-8",
        ) as handle:

            self.joint_map = (
                json.load(handle)
            )

        self.canonical_joint_order = list(
            self.mapping[
                "canonical_body_joint_order"
            ]
        )

        self.excluded_toes = list(
            self.mapping[
                "simulation_only_excluded_joints"
            ]
        )

        self.noncommandable_joints = list(
            self.mapping[
                "noncommandable_control_state_joints"
            ]
        )

        hardware_entries = [
            item
            for item in self.joint_map["joints"]
            if item.get(
                "hardware_command_index"
            )
            is not None
        ]

        hardware_entries.sort(
            key=lambda item: int(
                item[
                    "hardware_command_index"
                ]
            )
        )

        self.command_joint_order = [
            str(
                item["ros_joint_name"]
            )
            for item in hardware_entries
        ]

        self.body_frame_by_joint = {
            str(
                item["ros_joint_name"]
            ): str(
                item["mujoco_body_name"]
            )
            for item
            in self.joint_map["joints"]
            if item.get(
                "mujoco_body_name"
            )
        }

        #
        # Load the complete 27-joint
        # MuJoCo-equivalent rigid-body model.
        #
        self.full_model = (
            self._load_mjcf_model(
                self.mjcf_path
            )
        )

        self.full_reference_q = (
            pin.neutral(
                self.full_model
            )
        )

        #
        # The toe joints are simulation-only
        # passive coordinates. Build the
        # production WBC model by locking them.
        #
        toe_joint_ids = []

        for toe_name in self.excluded_toes:

            if not (
                self.full_model
                .existJointName(
                    toe_name
                )
            ):

                raise RuntimeError(
                    (
                        "raw Pinocchio MJCF "
                        "model is missing "
                        "toe joint: "
                        f"{toe_name}"
                    )
                )

            toe_joint_ids.append(
                int(
                    self.full_model
                    .getJointId(
                        toe_name
                    )
                )
            )

        self.model = (
            pin.buildReducedModel(
                self.full_model,
                toe_joint_ids,
                self.full_reference_q,
            )
        )

        self.data = (
            self.model.createData()
        )

        self._validate_reduced_model()

        self._build_joint_index_maps()

    @staticmethod
    def _require_file(
        path: Path,
    ) -> None:

        if not path.is_file():

            raise RuntimeError(
                (
                    "required file does "
                    "not exist: "
                    f"{path}"
                )
            )

    @staticmethod
    def _load_mjcf_model(
        path: Path,
    ):

        #
        # Compatibility path for Pinocchio
        # Python APIs exposing the direct
        # MJCF model loader.
        #
        if hasattr(
            pin,
            "buildModelFromMJCF",
        ):

            result = (
                pin.buildModelFromMJCF(
                    str(path)
                )
            )

            #
            # Some bindings / overloads may
            # return additional objects.
            #
            if isinstance(
                result,
                tuple,
            ):
                return result[0]

            return result

        #
        # Compatibility fallback through
        # RobotWrapper where available.
        #
        robot_wrapper = getattr(
            pin,
            "RobotWrapper",
            None,
        )

        if (
            robot_wrapper is not None
            and hasattr(
                robot_wrapper,
                "BuildFromMJCF",
            )
        ):

            robot = (
                robot_wrapper.BuildFromMJCF(
                    str(path)
                )
            )

            return robot.model

        raise RuntimeError(
            (
                "installed Pinocchio "
                "Python bindings do not "
                "expose an MJCF loader"
            )
        )

    def _validate_reduced_model(
        self,
    ) -> None:

        if (
            len(
                self.canonical_joint_order
            )
            != 25
        ):

            raise RuntimeError(
                (
                    "canonical WBC joint "
                    "count is "
                    f"{len(self.canonical_joint_order)}, "
                    "expected 25"
                )
            )

        if (
            len(
                self.command_joint_order
            )
            != 23
        ):

            raise RuntimeError(
                (
                    "command joint count is "
                    f"{len(self.command_joint_order)}, "
                    "expected 23"
                )
            )

        if self.model.nq != 32:

            raise RuntimeError(
                (
                    "reduced Pinocchio "
                    f"nq={self.model.nq}, "
                    "expected 32"
                )
            )

        if self.model.nv != 31:

            raise RuntimeError(
                (
                    "reduced Pinocchio "
                    f"nv={self.model.nv}, "
                    "expected 31"
                )
            )

        #
        # Toes must no longer be movable
        # joints in the reduced WBC model.
        #
        for toe_name in (
            self.excluded_toes
        ):

            if self.model.existJointName(
                toe_name
            ):

                raise RuntimeError(
                    (
                        "simulation-only toe "
                        "was not removed: "
                        f"{toe_name}"
                    )
                )

        #
        # All canonical 25 state joints
        # must remain.
        #
        for joint_name in (
            self.canonical_joint_order
        ):

            if not (
                self.model
                .existJointName(
                    joint_name
                )
            ):

                raise RuntimeError(
                    (
                        "canonical WBC joint "
                        "missing from reduced "
                        "model: "
                        f"{joint_name}"
                    )
                )

        #
        # Reserved wrist-yaw joints remain
        # state coordinates.
        #
        for joint_name in (
            self.noncommandable_joints
        ):

            if joint_name not in (
                self.canonical_joint_order
            ):

                raise RuntimeError(
                    (
                        "reserved WBC joint "
                        "missing from canonical "
                        "state: "
                        f"{joint_name}"
                    )
                )

        #
        # Every actuator command joint must
        # be represented in the WBC state.
        #
        for joint_name in (
            self.command_joint_order
        ):

            if joint_name not in (
                self.canonical_joint_order
            ):

                raise RuntimeError(
                    (
                        "command joint missing "
                        "from canonical WBC "
                        "state: "
                        f"{joint_name}"
                    )
                )

        #
        # Reserved wrist-yaw joints must not
        # appear in the 23-element command
        # order.
        #
        if (
            set(
                self.command_joint_order
            )
            &
            set(
                self.noncommandable_joints
            )
        ):

            raise RuntimeError(
                (
                    "reserved wrist-yaw "
                    "joint unexpectedly "
                    "appears in command order"
                )
            )

    def _build_joint_index_maps(
        self,
    ) -> None:

        self.q_index_by_joint: Dict[
            str,
            int,
        ] = {}

        self.v_index_by_joint: Dict[
            str,
            int,
        ] = {}

        #
        # Never assume Pinocchio body-joint
        # array ordering. Discover idx_q and
        # idx_v by joint name.
        #
        for joint_name in (
            self.canonical_joint_order
        ):

            joint_id = int(
                self.model.getJointId(
                    joint_name
                )
            )

            joint = (
                self.model.joints[
                    joint_id
                ]
            )

            if (
                int(joint.nq) != 1
                or int(joint.nv) != 1
            ):

                raise RuntimeError(
                    (
                        "expected 1-DoF "
                        "body joint for "
                        f"{joint_name}, "
                        f"got nq={joint.nq}, "
                        f"nv={joint.nv}"
                    )
                )

            self.q_index_by_joint[
                joint_name
            ] = int(
                joint.idx_q
            )

            self.v_index_by_joint[
                joint_name
            ] = int(
                joint.idx_v
            )

        #
        # Validate free-floating base.
        #
        if not (
            self.model.existJointName(
                "floating_base"
            )
        ):

            raise RuntimeError(
                (
                    "reduced Pinocchio model "
                    "does not contain "
                    "floating_base"
                )
            )

        base_id = int(
            self.model.getJointId(
                "floating_base"
            )
        )

        base_joint = (
            self.model.joints[
                base_id
            ]
        )

        if (
            int(base_joint.nq) != 7
            or int(base_joint.nv) != 6
        ):

            raise RuntimeError(
                (
                    "floating_base is not "
                    "a 7-configuration / "
                    "6-velocity free joint"
                )
            )

        self.base_q_index = int(
            base_joint.idx_q
        )

        self.base_v_index = int(
            base_joint.idx_v
        )

    def neutral_configuration(
        self,
    ) -> np.ndarray:

        return np.array(
            pin.neutral(
                self.model
            ),
            dtype=float,
            copy=True,
        )

    def zero_velocity(
        self,
    ) -> np.ndarray:

        return np.zeros(
            self.model.nv,
            dtype=float,
        )

    def pack_state(
        self,
        base_position_xyz: Sequence[
            float
        ],
        base_quaternion_xyzw: Sequence[
            float
        ],
        base_linear_velocity_xyz: Sequence[
            float
        ],
        base_angular_velocity_xyz: Sequence[
            float
        ],
        joint_positions: Sequence[
            float
        ],
        joint_velocities: Sequence[
            float
        ],
    ) -> Tuple[
        np.ndarray,
        np.ndarray,
    ]:

        if len(
            base_position_xyz
        ) != 3:

            raise ValueError(
                (
                    "base_position_xyz "
                    "must contain exactly "
                    "3 values"
                )
            )

        if len(
            base_quaternion_xyzw
        ) != 4:

            raise ValueError(
                (
                    "base_quaternion_xyzw "
                    "must contain exactly "
                    "4 values"
                )
            )

        if len(
            base_linear_velocity_xyz
        ) != 3:

            raise ValueError(
                (
                    "base_linear_velocity_xyz "
                    "must contain exactly "
                    "3 values"
                )
            )

        if len(
            base_angular_velocity_xyz
        ) != 3:

            raise ValueError(
                (
                    "base_angular_velocity_xyz "
                    "must contain exactly "
                    "3 values"
                )
            )

        if len(
            joint_positions
        ) != 25:

            raise ValueError(
                (
                    "joint_positions "
                    "must contain exactly "
                    "25 values"
                )
            )

        if len(
            joint_velocities
        ) != 25:

            raise ValueError(
                (
                    "joint_velocities "
                    "must contain exactly "
                    "25 values"
                )
            )

        q = (
            self.neutral_configuration()
        )

        v = (
            self.zero_velocity()
        )

        base_position = np.asarray(
            base_position_xyz,
            dtype=float,
        )

        quaternion = np.asarray(
            base_quaternion_xyzw,
            dtype=float,
        )

        base_linear = np.asarray(
            base_linear_velocity_xyz,
            dtype=float,
        )

        base_angular = np.asarray(
            base_angular_velocity_xyz,
            dtype=float,
        )

        joint_q = np.asarray(
            joint_positions,
            dtype=float,
        )

        joint_v = np.asarray(
            joint_velocities,
            dtype=float,
        )

        all_values = np.concatenate(
            [
                base_position,
                quaternion,
                base_linear,
                base_angular,
                joint_q,
                joint_v,
            ]
        )

        if not np.all(
            np.isfinite(
                all_values
            )
        ):

            raise ValueError(
                "state contains NaN or Inf"
            )

        #
        # Normalize quaternion rather than
        # allowing malformed configuration
        # into the rigid-body model.
        #
        quat_norm = float(
            np.linalg.norm(
                quaternion
            )
        )

        if quat_norm <= 1.0e-12:

            raise ValueError(
                (
                    "base quaternion "
                    "norm is zero"
                )
            )

        quaternion = (
            quaternion
            / quat_norm
        )

        q[
            self.base_q_index:
            self.base_q_index + 3
        ] = base_position

        q[
            self.base_q_index + 3:
            self.base_q_index + 7
        ] = quaternion

        v[
            self.base_v_index:
            self.base_v_index + 3
        ] = base_linear

        v[
            self.base_v_index + 3:
            self.base_v_index + 6
        ] = base_angular

        #
        # Canonical 25-state array
        # -> name
        # -> Pinocchio index.
        #
        for (
            state_index,
            joint_name,
        ) in enumerate(
            self.canonical_joint_order
        ):

            q[
                self.q_index_by_joint[
                    joint_name
                ]
            ] = joint_q[
                state_index
            ]

            v[
                self.v_index_by_joint[
                    joint_name
                ]
            ] = joint_v[
                state_index
            ]

        if not pin.isNormalized(
            self.model,
            q,
        ):

            raise RuntimeError(
                (
                    "constructed Pinocchio "
                    "configuration is not "
                    "normalized"
                )
            )

        return q, v

    def compute_dynamics(
        self,
        q: np.ndarray,
        v: np.ndarray,
    ) -> Dict[
        str,
        np.ndarray,
    ]:

        if q.shape != (
            self.model.nq,
        ):

            raise ValueError(
                (
                    f"q shape {q.shape} "
                    "does not equal "
                    f"({self.model.nq},)"
                )
            )

        if v.shape != (
            self.model.nv,
        ):

            raise ValueError(
                (
                    f"v shape {v.shape} "
                    "does not equal "
                    f"({self.model.nv},)"
                )
            )

        if (
            not np.all(
                np.isfinite(q)
            )
            or not np.all(
                np.isfinite(v)
            )
        ):

            raise ValueError(
                "q or v contains NaN or Inf"
            )

        pin.forwardKinematics(
            self.model,
            self.data,
            q,
            v,
        )

        pin.updateFramePlacements(
            self.model,
            self.data,
        )

        #
        # Composite Rigid Body Algorithm.
        #
        mass_matrix = np.array(
            pin.crba(
                self.model,
                self.data,
                q,
            ),
            dtype=float,
            copy=True,
        )

        #
        # Explicit numerical symmetrization.
        #
        mass_matrix = (
            0.5
            * (
                mass_matrix
                + mass_matrix.T
            )
        )

        #
        # Coriolis + centrifugal + gravity.
        #
        nonlinear = np.array(
            pin.nonLinearEffects(
                self.model,
                self.data,
                q,
                v,
            ),
            dtype=float,
            copy=True,
        ).reshape(-1)

        com = np.array(
            pin.centerOfMass(
                self.model,
                self.data,
                q,
                v,
            ),
            dtype=float,
            copy=True,
        ).reshape(3)

        return {
            "M": mass_matrix,
            "h": nonlinear,
            "com": com,
        }

    def frame_id(
        self,
        frame_name: str,
    ) -> int:

        if hasattr(
            self.model,
            "existFrame",
        ):

            if not (
                self.model.existFrame(
                    frame_name
                )
            ):

                raise RuntimeError(
                    (
                        "Pinocchio frame "
                        "does not exist: "
                        f"{frame_name}"
                    )
                )

        frame_id = int(
            self.model.getFrameId(
                frame_name
            )
        )

        if frame_id >= len(
            self.model.frames
        ):

            raise RuntimeError(
                (
                    "Pinocchio frame "
                    "does not exist: "
                    f"{frame_name}"
                )
            )

        return frame_id

    def frame_jacobian(
        self,
        q: np.ndarray,
        frame_name: str,
    ) -> np.ndarray:

        frame_id = (
            self.frame_id(
                frame_name
            )
        )

        #
        # Compatibility with different
        # Pinocchio Python binding styles.
        #
        reference_frame = getattr(
            getattr(
                pin,
                "ReferenceFrame",
                pin,
            ),
            "LOCAL_WORLD_ALIGNED",
        )

        jacobian = (
            pin.computeFrameJacobian(
                self.model,
                self.data,
                q,
                frame_id,
                reference_frame,
            )
        )

        return np.array(
            jacobian,
            dtype=float,
            copy=True,
        )

    def task_frame_names(
        self,
    ) -> Dict[
        str,
        str,
    ]:

        #
        # Use the already validated
        # MuJoCo ROS mapping rather than
        # inventing independent link names.
        #
        required_joints = {
            "left_foot":
                "left_ankle_roll_joint",

            "right_foot":
                "right_ankle_roll_joint",

            "left_wrist":
                "left_wrist_yaw_joint",

            "right_wrist":
                "right_wrist_yaw_joint",
        }

        result: Dict[
            str,
            str,
        ] = {}

        for (
            task_name,
            joint_name,
        ) in required_joints.items():

            frame_name = (
                self.body_frame_by_joint
                .get(
                    joint_name
                )
            )

            if not frame_name:

                raise RuntimeError(
                    (
                        "no body-frame "
                        "mapping for "
                        f"{joint_name}"
                    )
                )

            result[
                task_name
            ] = frame_name

        return result
