"""
Static COM and support-polygon preview for a pose that has not been executed.

The live estimators (kinematic_com_estimator, support_polygon_estimator)
measure the robot after it reaches a pose. This module predicts the same
quantities from the pose joint angles alone, so a pose can be checked in
the Motions tab before it is executed.

Model and support geometry are shared with the live support polygon
estimator: the same MJCF, the same foot collision geoms, the same geom
sampling and convex hull, and the same 40 mm sole height tolerance.

Static assumptions (reported in every response):

- The robot stands on level ground and does not move.
- A support foot rests flat on the ground and the body attitude follows
  from the leg joint angles. Both feet, the left foot and the right foot
  are tried as support; a candidate is kept only when its support feet
  end up on the ground. Double support is preferred, then the only
  consistent single foot, then the one needing the smaller body tilt.
- A foot is in contact when its lowest point is within
  CONTACT_HEIGHT_TOLERANCE_M of the ground.
- Joints the pose does not command (toes, wrists) are held at zero.

A preview cannot capture dynamics, slipping, controller tracking error or
contact compliance. A pose that passes here can still fall when executed.
"""

from __future__ import annotations

import math
import threading
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import mujoco
import numpy as np
from fastapi import HTTPException
from pydantic import BaseModel

from humanoid_control.support_polygon_estimator import (
    SupportPolygonEstimator,
    convex_hull,
    polygon_area_and_centroid,
)


MODEL_PATH = Path(
    "/home/member1/robot_project/humanoid_robot/ros2_ws/"
    "src/humanoid_mujoco/models/asimo/xmls/asimov_integration.xml"
)

PELVIS_BODY_NAME = "pelvis_link"
LEFT_ANKLE_JOINT_NAME = "left_ankle_roll_joint"
RIGHT_ANKLE_JOINT_NAME = "right_ankle_roll_joint"

# Same value as config/support_polygon_estimator.yaml.
SOLE_HEIGHT_TOLERANCE_M = 0.040

# Preview assumption: a foot whose lowest point is within this height of
# the ground is treated as a support foot.
CONTACT_HEIGHT_TOLERANCE_M = 0.010

# Walk-pose validation acceptance threshold (COM edge margin).
MINIMUM_COM_MARGIN_M = 0.010

# Contact points are sole samples on the ground, thinned to one per cell
# of this size so the plot shows the contact patch, not every sample.
CONTACT_POINT_CELL_M = 0.030

COMMAND_JOINT_COUNT = 23


class PoseStabilityPreviewRequest(BaseModel):
    joint_names: List[str]
    positions: List[float]


class PoseStabilityPreviewBatchRequest(BaseModel):
    poses: List[PoseStabilityPreviewRequest]


MAXIMUM_BATCH_POSES = 200


class _SupportGeometry:
    """
    Borrow the live estimator's model and geometry helpers without
    creating a ROS node, so both use identical support geometry.
    """

    _name = staticmethod(SupportPolygonEstimator._name)
    _ring_points = staticmethod(SupportPolygonEstimator._ring_points)
    _body_is_descendant = SupportPolygonEstimator._body_is_descendant
    _collect_collision_geoms = SupportPolygonEstimator._collect_collision_geoms
    _geom_local_sample_points = SupportPolygonEstimator._geom_local_sample_points

    def __init__(self, model: mujoco.MjModel) -> None:
        self.model = model


class PoseStabilityPreview:

    def __init__(self, model_path: Path) -> None:
        self._lock = threading.Lock()

        self.model = mujoco.MjModel.from_xml_path(str(model_path))
        self.data = mujoco.MjData(self.model)
        self.model_path = model_path

        geometry = _SupportGeometry(self.model)
        self._sample_points = geometry._geom_local_sample_points

        self.pelvis_body_id = self._body_id(PELVIS_BODY_NAME)
        self.root_body_id = int(self.model.body_rootid[self.pelvis_body_id])

        self.foot_body_ids: Dict[str, int] = {}
        self.foot_geom_ids: Dict[str, List[int]] = {}

        for side, joint_name in (
            ("left", LEFT_ANKLE_JOINT_NAME),
            ("right", RIGHT_ANKLE_JOINT_NAME),
        ):
            joint_id = self._joint_id(joint_name)
            body_id = int(self.model.jnt_bodyid[joint_id])

            self.foot_body_ids[side] = body_id
            self.foot_geom_ids[side] = geometry._collect_collision_geoms(body_id)

            if not self.foot_geom_ids[side]:
                raise ValueError(f"no {side} foot collision geoms in {model_path}")

        self.free_qpos_address: Optional[int] = None
        self.scalar_qpos_address: Dict[str, int] = {}

        for joint_id in range(int(self.model.njnt)):
            joint_type = int(self.model.jnt_type[joint_id])
            address = int(self.model.jnt_qposadr[joint_id])

            if joint_type == int(mujoco.mjtJoint.mjJNT_FREE):
                self.free_qpos_address = address
                continue

            if joint_type in (
                int(mujoco.mjtJoint.mjJNT_HINGE),
                int(mujoco.mjtJoint.mjJNT_SLIDE),
            ):
                name = mujoco.mj_id2name(
                    self.model,
                    mujoco.mjtObj.mjOBJ_JOINT,
                    joint_id,
                )
                if name:
                    self.scalar_qpos_address[str(name)] = address

        if self.free_qpos_address is None:
            raise ValueError("model has no floating base joint")

        # Sole normal in each foot frame, taken from the zero pose with a
        # level pelvis, where the feet stand flat.
        self._set_configuration({}, np.array([1.0, 0.0, 0.0, 0.0]))
        self.sole_normal_local = {
            side: self._rotation(body_id).T @ np.array([0.0, 0.0, 1.0])
            for side, body_id in self.foot_body_ids.items()
        }

    # ------------------------------------------------------------------
    # Model helpers
    # ------------------------------------------------------------------

    def _body_id(self, name: str) -> int:
        body_id = int(mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, name))
        if body_id < 0:
            raise ValueError(f"body not found: {name}")
        return body_id

    def _joint_id(self, name: str) -> int:
        joint_id = int(mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, name))
        if joint_id < 0:
            raise ValueError(f"joint not found: {name}")
        return joint_id

    def _rotation(self, body_id: int) -> np.ndarray:
        return np.asarray(self.data.xmat[body_id], dtype=float).reshape(3, 3)

    def _set_configuration(
        self,
        positions: Dict[str, float],
        base_quaternion: np.ndarray,
    ) -> None:
        mujoco.mj_resetData(self.model, self.data)

        address = self.free_qpos_address
        self.data.qpos[address:address + 3] = 0.0
        self.data.qpos[address + 3:address + 7] = base_quaternion

        for name, value in positions.items():
            self.data.qpos[self.scalar_qpos_address[name]] = value

        mujoco.mj_forward(self.model, self.data)

    def _foot_points_world(self, side: str) -> np.ndarray:
        points: List[np.ndarray] = []

        for geom_id in self.foot_geom_ids[side]:
            position = np.asarray(self.data.geom_xpos[geom_id], dtype=float)
            rotation = np.asarray(self.data.geom_xmat[geom_id], dtype=float).reshape(3, 3)

            for local_point in self._sample_points(geom_id):
                points.append(position + rotation @ local_point)

        return np.asarray(points, dtype=float)

    @staticmethod
    def _quaternion_from_rotation(rotation: np.ndarray) -> np.ndarray:
        quaternion = np.zeros(4)
        mujoco.mju_mat2Quat(quaternion, rotation.reshape(9))
        return quaternion

    @staticmethod
    def _align_to_vertical(vector: np.ndarray) -> np.ndarray:
        """Smallest rotation that turns `vector` into world +Z."""
        source = vector / np.linalg.norm(vector)
        target = np.array([0.0, 0.0, 1.0])

        axis = np.cross(source, target)
        sine = float(np.linalg.norm(axis))
        cosine = float(np.dot(source, target))

        if sine < 1e-12:
            return np.eye(3)

        axis /= sine
        skew = np.array(
            [
                [0.0, -axis[2], axis[1]],
                [axis[2], 0.0, -axis[0]],
                [-axis[1], axis[0], 0.0],
            ]
        )
        angle = math.atan2(sine, cosine)

        return (
            np.eye(3)
            + math.sin(angle) * skew
            + (1.0 - math.cos(angle)) * (skew @ skew)
        )

    # ------------------------------------------------------------------
    # Planar geometry
    # ------------------------------------------------------------------

    @staticmethod
    def _signed_margin(
        point: Tuple[float, float],
        polygon: Sequence[Tuple[float, float]],
    ) -> Tuple[Optional[float], Optional[Tuple[float, float]]]:
        """
        Distance from `point` to the polygon boundary (positive inside,
        negative outside) and the nearest boundary point.
        `polygon` is the counter-clockwise convex hull.
        """
        if len(polygon) < 3:
            return None, None

        px, py = point
        inside = True
        nearest = math.inf
        nearest_point: Optional[Tuple[float, float]] = None

        for index, (ax, ay) in enumerate(polygon):
            bx, by = polygon[(index + 1) % len(polygon)]

            ex, ey = bx - ax, by - ay
            length_sq = ex * ex + ey * ey

            if length_sq <= 0.0:
                continue

            # Counter-clockwise hull: the interior is left of every edge.
            if ex * (py - ay) - ey * (px - ax) < 0.0:
                inside = False

            t = max(0.0, min(1.0, ((px - ax) * ex + (py - ay) * ey) / length_sq))
            qx, qy = ax + t * ex, ay + t * ey
            distance = math.hypot(px - qx, py - qy)

            if distance < nearest:
                nearest = distance
                nearest_point = (qx, qy)

        return (nearest if inside else -nearest), nearest_point

    @staticmethod
    def _inset_polygon(
        polygon: Sequence[Tuple[float, float]],
        distance: float,
    ) -> List[Tuple[float, float]]:
        """
        The region at least `distance` inside a counter-clockwise convex
        polygon: the polygon clipped by every edge moved inward. Empty when
        no point is that far from all edges.
        """
        if len(polygon) < 3:
            return []

        region = [tuple(vertex) for vertex in polygon]

        for index, (ax, ay) in enumerate(polygon):
            bx, by = polygon[(index + 1) % len(polygon)]
            ex, ey = bx - ax, by - ay
            length = math.hypot(ex, ey)

            if length <= 1e-12:
                continue

            # Inward normal of a counter-clockwise edge, and the offset line.
            nx, ny = -ey / length, ex / length

            def depth(vertex):
                return (vertex[0] - ax) * nx + (vertex[1] - ay) * ny - distance

            clipped: List[Tuple[float, float]] = []

            for current, following in zip(region, region[1:] + region[:1]):
                d_current, d_following = depth(current), depth(following)

                if d_current >= 0.0:
                    clipped.append(current)

                if (d_current >= 0.0) != (d_following >= 0.0):
                    t = d_current / (d_current - d_following)
                    clipped.append(
                        (
                            current[0] + t * (following[0] - current[0]),
                            current[1] + t * (following[1] - current[1]),
                        )
                    )

            region = clipped

            if len(region) < 3:
                return []

        return region

    @staticmethod
    def _thin_points(
        points: Sequence[Tuple[float, float]],
        cell: float,
    ) -> List[Tuple[float, float]]:
        """One point per occupied grid cell: the mean of the points in it."""
        cells: Dict[Tuple[int, int], List[Tuple[float, float]]] = {}

        for x, y in points:
            cells.setdefault((math.floor(x / cell), math.floor(y / cell)), []).append((x, y))

        return [
            (
                sum(x for x, _ in members) / len(members),
                sum(y for _, y in members) / len(members),
            )
            for _, members in sorted(cells.items())
        ]

    # ------------------------------------------------------------------
    # Preview
    # ------------------------------------------------------------------

    def preview(self, joint_names: Sequence[str], positions: Sequence[float]) -> dict:
        if len(joint_names) != len(positions):
            raise ValueError("joint_names and positions differ in length")

        if len(set(joint_names)) != len(joint_names):
            raise ValueError("duplicate joint names")

        if not all(math.isfinite(float(value)) for value in positions):
            raise ValueError("positions contain non-finite values")

        unknown = [name for name in joint_names if name not in self.scalar_qpos_address]
        if unknown:
            raise ValueError("unknown joints: " + ", ".join(unknown))

        commanded = {str(name): float(value) for name, value in zip(joint_names, positions)}
        zero_assumed = sorted(set(self.scalar_qpos_address) - set(commanded))

        with self._lock:
            return self._preview_locked(commanded, zero_assumed)

    def _level_stance(
        self,
        commanded: Dict[str, float],
        stance: Sequence[str],
    ) -> Tuple[np.ndarray, Dict[str, float], bool]:
        """
        Level the stance sole(s) and report the resulting pelvis rotation,
        each foot's lowest height, and whether the stance is consistent:
        every stance foot is on the ground and no other foot is below it.
        """
        self._set_configuration(commanded, np.array([1.0, 0.0, 0.0, 0.0]))

        sole_normal = sum(
            self._rotation(self.foot_body_ids[side]) @ self.sole_normal_local[side]
            for side in stance
        )
        pelvis_rotation = (
            self._align_to_vertical(sole_normal)
            @ self._rotation(self.pelvis_body_id)
        )

        self._set_configuration(
            commanded,
            self._quaternion_from_rotation(pelvis_rotation),
        )

        foot_lowest = {
            side: float(self._foot_points_world(side)[:, 2].min())
            for side in self.foot_body_ids
        }
        ground_z = min(foot_lowest.values())

        consistent = all(
            foot_lowest[side] - ground_z <= CONTACT_HEIGHT_TOLERANCE_M
            for side in stance
        )

        return pelvis_rotation, foot_lowest, consistent

    def _preview_locked(self, commanded: Dict[str, float], zero_assumed: List[str]) -> dict:
        warnings: List[str] = []

        # 1. Find a resting attitude. Each candidate levels one or both
        #    soles; it is physically consistent when its stance feet end
        #    up on the ground rather than above the other foot.
        candidates = {}
        for stance in (("left", "right"), ("left",), ("right",)):
            rotation, foot_lowest, consistent = self._level_stance(commanded, stance)
            if consistent:
                candidates[stance] = rotation

        if ("left", "right") in candidates:
            stance = ("left", "right")
        elif len(candidates) == 1:
            stance = next(iter(candidates))
        elif candidates:
            # Either foot could carry the robot. Show the attitude that
            # needs the smaller pelvis tilt.
            stance = min(
                candidates,
                key=lambda key: math.acos(max(-1.0, min(1.0, candidates[key][2, 2]))),
            )
            warnings.append(
                "either foot could be the support foot; "
                f"showing {stance[0]} support (smaller body tilt)"
            )
        else:
            stance = ("left", "right")
            candidates[stance] = self._level_stance(commanded, stance)[0]
            warnings.append(
                "no consistent resting attitude found; "
                "showing both soles levelled"
            )

        # 2. Pose the model in the chosen attitude.
        self._set_configuration(
            commanded,
            self._quaternion_from_rotation(candidates[stance]),
        )

        # 3. Ground plane and contact.
        foot_points = {side: self._foot_points_world(side) for side in self.foot_body_ids}
        foot_lowest = {side: float(points[:, 2].min()) for side, points in foot_points.items()}
        ground_z = min(foot_lowest.values())

        contact = {
            side: foot_lowest[side] - ground_z <= CONTACT_HEIGHT_TOLERANCE_M
            for side in foot_points
        }

        # 4. Planar frame under the pelvis: x forward, y left, z up from the ground.
        pelvis_position = np.asarray(self.data.xpos[self.pelvis_body_id], dtype=float)
        pelvis_rotation = self._rotation(self.pelvis_body_id)

        heading = math.atan2(pelvis_rotation[1, 0], pelvis_rotation[0, 0])
        cos_h, sin_h = math.cos(-heading), math.sin(-heading)

        def to_plane(world: np.ndarray) -> Tuple[float, float]:
            dx = float(world[0] - pelvis_position[0])
            dy = float(world[1] - pelvis_position[1])
            return (cos_h * dx - sin_h * dy, sin_h * dx + cos_h * dy)

        # Same sole rule as the live estimator: points within the sole
        # height tolerance of that foot's own lowest point.
        foot_polygons = {}
        for side, points in foot_points.items():
            sole = [
                to_plane(point)
                for point in points
                if point[2] <= foot_lowest[side] + SOLE_HEIGHT_TOLERANCE_M
            ]
            foot_polygons[side] = convex_hull(sole)

        # Sole samples touching the ground; empty for a lifted foot.
        contact_points = {
            side: self._thin_points(
                [
                    to_plane(point)
                    for point in points
                    if point[2] <= ground_z + CONTACT_HEIGHT_TOLERANCE_M
                ],
                CONTACT_POINT_CELL_M,
            )
            for side, points in foot_points.items()
        }

        support_points = [
            vertex
            for side in foot_points
            if contact[side]
            for vertex in foot_polygons[side]
        ]
        support_polygon = convex_hull(support_points)
        support_area, _ = polygon_area_and_centroid(support_polygon)

        com_world = np.asarray(self.data.subtree_com[self.root_body_id], dtype=float)
        com_plane = to_plane(com_world)
        margin, nearest_edge_point = self._signed_margin(com_plane, support_polygon)
        safe_polygon = self._inset_polygon(support_polygon, MINIMUM_COM_MARGIN_M)

        if contact["left"] and contact["right"]:
            support_mode = "DOUBLE"
        elif contact["left"]:
            support_mode = "LEFT"
        elif contact["right"]:
            support_mode = "RIGHT"
        else:
            support_mode = "FLIGHT"

        roll = math.degrees(math.atan2(pelvis_rotation[2, 1], pelvis_rotation[2, 2]))
        pitch = math.degrees(-math.asin(max(-1.0, min(1.0, float(pelvis_rotation[2, 0])))))

        def polygon_list(polygon) -> List[List[float]]:
            return [[round(x, 5), round(y, 5)] for x, y in polygon]

        return {
            "ok": True,
            "frame": "ground_under_pelvis",
            "frame_description": "x forward, y left, origin under the pelvis on the ground",
            "units": "m",
            "support_mode": support_mode,
            "left_contact": bool(contact["left"]),
            "right_contact": bool(contact["right"]),
            "left_foot_polygon": polygon_list(foot_polygons["left"]),
            "right_foot_polygon": polygon_list(foot_polygons["right"]),
            "left_contact_points": polygon_list(contact_points["left"]),
            "right_contact_points": polygon_list(contact_points["right"]),
            "support_polygon": polygon_list(support_polygon),
            "support_area_m2": round(float(support_area), 6),
            "com": {
                "x": round(com_plane[0], 5),
                "y": round(com_plane[1], 5),
                "height": round(float(com_world[2] - ground_z), 5),
            },
            "com_margin_m": None if margin is None else round(margin, 5),
            "com_nearest_edge_point": (
                None
                if nearest_edge_point is None
                else [round(nearest_edge_point[0], 5), round(nearest_edge_point[1], 5)]
            ),
            "safe_polygon": polygon_list(safe_polygon),
            "minimum_com_margin_m": MINIMUM_COM_MARGIN_M,
            "com_margin_ok": margin is not None and margin >= MINIMUM_COM_MARGIN_M,
            "left_foot_clearance_m": round(foot_lowest["left"] - ground_z, 5),
            "right_foot_clearance_m": round(foot_lowest["right"] - ground_z, 5),
            "pelvis_height_m": round(float(pelvis_position[2] - ground_z), 5),
            "pelvis_roll_deg": round(roll, 3),
            "pelvis_pitch_deg": round(pitch, 3),
            "total_mass_kg": round(float(self.model.body_subtreemass[self.root_body_id]), 4),
            "zero_assumed_joints": zero_assumed,
            "contact_height_tolerance_m": CONTACT_HEIGHT_TOLERANCE_M,
            "sole_height_tolerance_m": SOLE_HEIGHT_TOLERANCE_M,
            "model": str(self.model_path),
            "assumptions": [
                "static: no motion, dynamics, slipping or tracking error",
                "level ground; the support foot rests flat and the body attitude follows the legs",
                f"a foot within {CONTACT_HEIGHT_TOLERANCE_M * 1000:.0f} mm of the ground is in contact",
                "joints not in the pose are held at zero",
            ],
            "warnings": warnings,
        }


_PREVIEW: Optional[PoseStabilityPreview] = None
_PREVIEW_LOCK = threading.Lock()


def _preview_model() -> PoseStabilityPreview:
    global _PREVIEW

    with _PREVIEW_LOCK:
        if _PREVIEW is None:
            _PREVIEW = PoseStabilityPreview(MODEL_PATH)
        return _PREVIEW


def _preview_model_or_500() -> PoseStabilityPreview:
    try:
        return _preview_model()
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={
                "error": "preview_model_unavailable",
                "model": str(MODEL_PATH),
                "reason": f"{type(exc).__name__}: {exc}",
            },
        ) from exc


def pose_stability_preview_batch(request: PoseStabilityPreviewBatchRequest) -> dict:
    """Preview several poses in one request, e.g. every pose of an action."""

    if len(request.poses) > MAXIMUM_BATCH_POSES:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "too_many_poses",
                "maximum": MAXIMUM_BATCH_POSES,
                "received": len(request.poses),
            },
        )

    preview = _preview_model_or_500()
    results = []

    for pose in request.poses:
        if len(pose.joint_names) != COMMAND_JOINT_COUNT:
            results.append(
                {
                    "ok": False,
                    "error": (
                        f"expected {COMMAND_JOINT_COUNT} joints, "
                        f"received {len(pose.joint_names)}"
                    ),
                }
            )
            continue

        try:
            results.append(preview.preview(pose.joint_names, pose.positions))
        except ValueError as exc:
            results.append({"ok": False, "error": str(exc)})

    return {
        "ok": True,
        "minimum_com_margin_m": MINIMUM_COM_MARGIN_M,
        "results": results,
    }


def pose_stability_preview(request: PoseStabilityPreviewRequest) -> dict:
    """Predict the COM and support polygon of a pose without executing it."""

    if len(request.joint_names) != COMMAND_JOINT_COUNT:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "invalid_joint_count",
                "expected": COMMAND_JOINT_COUNT,
                "received": len(request.joint_names),
            },
        )

    preview = _preview_model_or_500()

    try:
        return preview.preview(request.joint_names, request.positions)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"error": "invalid_pose", "reason": str(exc)},
        ) from exc
