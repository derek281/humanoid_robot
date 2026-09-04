#!/usr/bin/env python3

"""
Kinematic foot-support polygon estimator for ASIMOV v1.

This file reconstructs the previously used Layer 05-06 support-polygon
runtime producer from the preserved project contracts and historical
implementation evidence.

Mandatory inputs
----------------
/humanoid/state/synchronized
    humanoid_control_msgs/msg/HumanoidState

/humanoid/state/contact
    humanoid_control_msgs/msg/ContactState

Outputs
-------
/humanoid/state/support_polygon
    humanoid_control_msgs/msg/SupportPolygonState

/diagnostics
    diagnostic_msgs/msg/DiagnosticArray

Service
-------
~/reset
    std_srvs/srv/Trigger

Design constraints
------------------
1. The canonical ASIMOV MJCF is used only as an offline rigid-body kinematics
   backend populated from HumanoidState. No live MuJoCo ground-truth state is
   subscribed or consumed.
2. Foot F/T, wrench, force-z, center-of-pressure, pressure-map, and simulator
   contact-force topics are forbidden from the mandatory calculation path.
3. ContactState alone selects the active support foot/feet.
4. The output polygon is expressed in pelvis_level, which shares the pelvis
   origin and heading while removing pelvis roll/pitch.
5. UNKNOWN and FLIGHT produce an invalid empty active support polygon.
6. This node generates support geometry. COM/DCM/static-stability calculation
   remains downstream.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import mujoco
import numpy as np
import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from geometry_msgs.msg import Point, Point32, Polygon
from humanoid_control_msgs.msg import ContactState, HumanoidState, SupportPolygonState
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from std_srvs.srv import Trigger


Point2 = Tuple[float, float]


def stamp_to_nanoseconds(stamp) -> int:
    """Convert a ROS Time-like message to integer nanoseconds."""
    return int(stamp.sec) * 1_000_000_000 + int(stamp.nanosec)


def copy_stamp(destination, source) -> None:
    """Copy one ROS timestamp message into another."""
    destination.sec = int(source.sec)
    destination.nanosec = int(source.nanosec)


def finite_sequence(values: Iterable[float]) -> bool:
    """Return True only when every numeric value is finite."""
    return all(math.isfinite(float(value)) for value in values)


def cross(origin: Point2, point_a: Point2, point_b: Point2) -> float:
    """Return the signed two-dimensional cross product."""
    return (
        (point_a[0] - origin[0]) * (point_b[1] - origin[1])
        - (point_a[1] - origin[1]) * (point_b[0] - origin[0])
    )


def convex_hull(points: Sequence[Point2]) -> List[Point2]:
    """Return a counter-clockwise convex hull using the monotonic chain."""
    unique_points = sorted(
        {
            (round(float(x), 9), round(float(y), 9))
            for x, y in points
            if math.isfinite(float(x)) and math.isfinite(float(y))
        }
    )

    if len(unique_points) <= 1:
        return list(unique_points)

    lower: List[Point2] = []
    for point in unique_points:
        while (
            len(lower) >= 2
            and cross(lower[-2], lower[-1], point) <= 0.0
        ):
            lower.pop()
        lower.append(point)

    upper: List[Point2] = []
    for point in reversed(unique_points):
        while (
            len(upper) >= 2
            and cross(upper[-2], upper[-1], point) <= 0.0
        ):
            upper.pop()
        upper.append(point)

    return lower[:-1] + upper[:-1]


def polygon_area_and_centroid(
    points: Sequence[Point2],
) -> Tuple[float, Point2]:
    """Return polygon area and centroid using the shoelace formula."""
    if len(points) < 3:
        return 0.0, (math.nan, math.nan)

    twice_area = 0.0
    centroid_x_numerator = 0.0
    centroid_y_numerator = 0.0

    for index, point in enumerate(points):
        next_point = points[(index + 1) % len(points)]
        edge_cross = (
            point[0] * next_point[1]
            - next_point[0] * point[1]
        )
        twice_area += edge_cross
        centroid_x_numerator += (
            point[0] + next_point[0]
        ) * edge_cross
        centroid_y_numerator += (
            point[1] + next_point[1]
        ) * edge_cross

    if abs(twice_area) < 1.0e-12:
        return 0.0, (math.nan, math.nan)

    area = 0.5 * abs(twice_area)
    centroid_x = centroid_x_numerator / (3.0 * twice_area)
    centroid_y = centroid_y_numerator / (3.0 * twice_area)

    return area, (centroid_x, centroid_y)


def make_polygon(points: Sequence[Point2]) -> Polygon:
    """Convert 2-D points to geometry_msgs/Polygon."""
    polygon = Polygon()

    for x_value, y_value in points:
        point = Point32()
        point.x = float(x_value)
        point.y = float(y_value)
        point.z = 0.0
        polygon.points.append(point)

    return polygon


def quaternion_to_roll_pitch(quaternion) -> Tuple[float, float]:
    """Extract roll and pitch from an x,y,z,w quaternion."""
    x = float(quaternion.x)
    y = float(quaternion.y)
    z = float(quaternion.z)
    w = float(quaternion.w)

    if not finite_sequence((x, y, z, w)):
        raise ValueError("pelvis quaternion is non-finite")

    norm = math.sqrt(x * x + y * y + z * z + w * w)
    if norm <= 1.0e-12:
        raise ValueError("pelvis quaternion has zero norm")

    x /= norm
    y /= norm
    z /= norm
    w /= norm

    sin_roll_cos_pitch = 2.0 * (w * x + y * z)
    cos_roll_cos_pitch = 1.0 - 2.0 * (x * x + y * y)
    roll = math.atan2(sin_roll_cos_pitch, cos_roll_cos_pitch)

    sin_pitch = 2.0 * (w * y - z * x)
    sin_pitch = max(-1.0, min(1.0, sin_pitch))
    pitch = math.asin(sin_pitch)

    return roll, pitch


def pelvis_to_level_rotation(
    roll: float,
    pitch: float,
) -> np.ndarray:
    """
    Return the historical pelvis -> pelvis_level rotation.

    pelvis_level shares the pelvis origin and heading but removes roll/pitch.
    """
    cos_roll = math.cos(roll)
    sin_roll = math.sin(roll)
    cos_pitch = math.cos(pitch)
    sin_pitch = math.sin(pitch)

    rotation_x = np.array(
        [
            [1.0, 0.0, 0.0],
            [0.0, cos_roll, -sin_roll],
            [0.0, sin_roll, cos_roll],
        ],
        dtype=float,
    )

    rotation_y = np.array(
        [
            [cos_pitch, 0.0, sin_pitch],
            [0.0, 1.0, 0.0],
            [-sin_pitch, 0.0, cos_pitch],
        ],
        dtype=float,
    )

    return rotation_y @ rotation_x


class SupportPolygonEstimator(Node):
    """Generate the active support polygon from model kinematics and contact."""

    def __init__(self) -> None:
        super().__init__("support_polygon_estimator")

        # ------------------------------------------------------------------
        # Parameters preserved from the historical Layer 05-06 estimator.
        # ------------------------------------------------------------------
        self.declare_parameter(
            "humanoid_state_topic",
            "/humanoid/state/synchronized",
        )
        self.declare_parameter(
            "contact_state_topic",
            "/humanoid/state/contact",
        )
        self.declare_parameter(
            "output_topic",
            "/humanoid/state/support_polygon",
        )
        self.declare_parameter(
            "output_frame_id",
            "pelvis_level",
        )
        self.declare_parameter(
            "model_path",
            "/home/member1/robot_project/humanoid_robot/ros2_ws/"
            "src/humanoid_mujoco/models/asimo/xmls/"
            "asimov_integration.xml",
        )
        self.declare_parameter(
            "pelvis_body_name",
            "pelvis_link",
        )
        self.declare_parameter(
            "left_ankle_joint_name",
            "left_ankle_roll_joint",
        )
        self.declare_parameter(
            "right_ankle_joint_name",
            "right_ankle_roll_joint",
        )
        self.declare_parameter(
            "zero_assumed_joints",
            ["left_toe_joint", "right_toe_joint"],
        )
        self.declare_parameter(
            "max_input_skew_sec",
            0.020,
        )
        self.declare_parameter(
            "max_source_age_sec",
            0.150,
        )
        self.declare_parameter(
            "future_tolerance_sec",
            0.010,
        )
        self.declare_parameter(
            "sole_height_tolerance_m",
            0.040,
        )
        self.declare_parameter(
            "minimum_foot_polygon_area_m2",
            0.0005,
        )
        self.declare_parameter(
            "minimum_support_polygon_area_m2",
            0.0010,
        )
        self.declare_parameter(
            "diagnostic_rate_hz",
            1.0,
        )
        self.declare_parameter(
            "estimation_rate_hz",
            10.0,
        )

        self.humanoid_state_topic = str(
            self.get_parameter("humanoid_state_topic").value
        )
        self.contact_state_topic = str(
            self.get_parameter("contact_state_topic").value
        )
        self.output_topic = str(
            self.get_parameter("output_topic").value
        )
        self.output_frame_id = str(
            self.get_parameter("output_frame_id").value
        )
        self.model_path = Path(
            str(self.get_parameter("model_path").value)
        ).expanduser()
        self.pelvis_body_name = str(
            self.get_parameter("pelvis_body_name").value
        )
        self.left_ankle_joint_name = str(
            self.get_parameter("left_ankle_joint_name").value
        )
        self.right_ankle_joint_name = str(
            self.get_parameter("right_ankle_joint_name").value
        )
        self.zero_assumed_joints = {
            str(name)
            for name in self.get_parameter("zero_assumed_joints").value
        }
        self.max_input_skew_sec = float(
            self.get_parameter("max_input_skew_sec").value
        )
        self.max_source_age_sec = float(
            self.get_parameter("max_source_age_sec").value
        )
        self.future_tolerance_sec = float(
            self.get_parameter("future_tolerance_sec").value
        )
        self.sole_height_tolerance_m = float(
            self.get_parameter("sole_height_tolerance_m").value
        )
        self.minimum_foot_polygon_area_m2 = float(
            self.get_parameter("minimum_foot_polygon_area_m2").value
        )
        self.minimum_support_polygon_area_m2 = float(
            self.get_parameter("minimum_support_polygon_area_m2").value
        )
        self.diagnostic_rate_hz = float(
            self.get_parameter("diagnostic_rate_hz").value
        )
        self.estimation_rate_hz = float(
            self.get_parameter("estimation_rate_hz").value
        )

        self.configuration_valid = True
        self.configuration_fault = ""
        self._validate_configuration()

        # ------------------------------------------------------------------
        # Model state.
        # ------------------------------------------------------------------
        self.model: Optional[mujoco.MjModel] = None
        self.data: Optional[mujoco.MjData] = None

        self.model_valid = False
        self.model_fault = "model not loaded"

        self.pelvis_body_id = -1
        self.left_support_root_body_id = -1
        self.right_support_root_body_id = -1

        self.left_support_root_body_name = ""
        self.right_support_root_body_name = ""

        self.left_geom_ids: List[int] = []
        self.right_geom_ids: List[int] = []

        self.scalar_joint_qpos_address: Dict[str, int] = {}
        self.required_model_joint_names: List[str] = []

        if self.configuration_valid:
            self.load_model()

        # ------------------------------------------------------------------
        # Runtime caches and counters.
        # ------------------------------------------------------------------
        self.latest_state: Optional[HumanoidState] = None
        self.latest_contact: Optional[ContactState] = None
        self.latest_contact_receipt_ns: Optional[int] = None

        self.sequence = 0
        self.received_state_count = 0
        self.received_contact_count = 0
        self.valid_output_count = 0
        self.invalid_output_count = 0
        self.reset_count = 0

        self.last_status_message = "waiting for synchronized state"
        self.last_support_mode = int(SupportPolygonState.SUPPORT_UNKNOWN)
        self.last_source_age_sec = 0.0
        self.last_input_skew_sec = 0.0
        self.last_left_area_m2 = 0.0
        self.last_right_area_m2 = 0.0
        self.last_support_area_m2 = 0.0
        self.last_left_vertex_count = 0
        self.last_right_vertex_count = 0
        self.last_support_vertex_count = 0
        self.last_synchronized_inputs = False
        self.last_polygon_valid = False
        self.last_estimate_valid = False

        # ------------------------------------------------------------------
        # ROS interfaces.
        # ------------------------------------------------------------------
        input_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        output_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=5,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        diagnostic_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.state_subscription = self.create_subscription(
            HumanoidState,
            self.humanoid_state_topic,
            self.state_cache_callback,
            input_qos,
        )

        self.contact_subscription = self.create_subscription(
            ContactState,
            self.contact_state_topic,
            self.contact_callback,
            input_qos,
        )

        self.output_publisher = self.create_publisher(
            SupportPolygonState,
            self.output_topic,
            input_qos,
        )

        self.diagnostic_publisher = self.create_publisher(
            DiagnosticArray,
            "/diagnostics",
            diagnostic_qos,
        )

        self.reset_service = self.create_service(
            Trigger,
            "~/reset",
            self.reset_callback,
        )

        self.estimation_timer = self.create_timer(
            1.0 / self.estimation_rate_hz,
            self.estimation_timer_callback,
        )

        self.diagnostic_timer = self.create_timer(
            1.0 / self.diagnostic_rate_hz,
            self.publish_diagnostics,
        )

        if self.model_valid:
            self.get_logger().info(
                "Support polygon MJCF model ready: "
                f"path={self.model_path} "
                f"left_root={self.left_support_root_body_name} "
                f"right_root={self.right_support_root_body_name} "
                f"left_geoms={len(self.left_geom_ids)} "
                f"right_geoms={len(self.right_geom_ids)}."
            )
        else:
            self.get_logger().error(
                "Support polygon model unavailable: "
                f"{self.model_fault}"
            )

    # ======================================================================
    # Configuration and model loading
    # ======================================================================

    def _validate_configuration(self) -> None:
        errors: List[str] = []

        if not self.humanoid_state_topic:
            errors.append("humanoid_state_topic is empty")
        if not self.contact_state_topic:
            errors.append("contact_state_topic is empty")
        if not self.output_topic:
            errors.append("output_topic is empty")
        if not self.output_frame_id:
            errors.append("output_frame_id is empty")
        if self.max_input_skew_sec < 0.0:
            errors.append("max_input_skew_sec cannot be negative")
        if self.max_source_age_sec <= 0.0:
            errors.append("max_source_age_sec must be positive")
        if self.future_tolerance_sec < 0.0:
            errors.append("future_tolerance_sec cannot be negative")
        if self.sole_height_tolerance_m <= 0.0:
            errors.append("sole_height_tolerance_m must be positive")
        if self.minimum_foot_polygon_area_m2 <= 0.0:
            errors.append("minimum_foot_polygon_area_m2 must be positive")
        if self.minimum_support_polygon_area_m2 <= 0.0:
            errors.append("minimum_support_polygon_area_m2 must be positive")
        if self.diagnostic_rate_hz <= 0.0:
            errors.append("diagnostic_rate_hz must be positive")
        if self.estimation_rate_hz <= 0.0:
            errors.append("estimation_rate_hz must be positive")

        self.configuration_valid = not errors
        self.configuration_fault = "; ".join(errors)

    @staticmethod
    def _name(model: mujoco.MjModel, object_type, object_id: int) -> str:
        value = mujoco.mj_id2name(model, object_type, int(object_id))
        return "" if value is None else str(value)

    def _body_is_descendant(
        self,
        body_id: int,
        root_body_id: int,
    ) -> bool:
        if self.model is None:
            return False

        current = int(body_id)

        while current >= 0:
            if current == root_body_id:
                return True

            parent = int(self.model.body_parentid[current])
            if parent == current:
                break
            current = parent

        return False

    def _collect_collision_geoms(
        self,
        root_body_id: int,
    ) -> List[int]:
        if self.model is None:
            return []

        result: List[int] = []

        for geom_id in range(int(self.model.ngeom)):
            body_id = int(self.model.geom_bodyid[geom_id])

            if not self._body_is_descendant(body_id, root_body_id):
                continue

            geom_name = self._name(
                self.model,
                mujoco.mjtObj.mjOBJ_GEOM,
                geom_id,
            ).lower()

            # Visual mesh geoms in the ASIMOV MJCF are not support geometry.
            if "visual" in geom_name:
                continue

            contype = int(self.model.geom_contype[geom_id])
            conaffinity = int(self.model.geom_conaffinity[geom_id])

            if contype == 0 and conaffinity == 0:
                continue

            result.append(geom_id)

        return result

    def load_model(self) -> None:
        """Load the canonical MJCF and discover support geometry."""
        try:
            if not self.model_path.is_file():
                raise FileNotFoundError(
                    f"model file does not exist: {self.model_path}"
                )

            self.model = mujoco.MjModel.from_xml_path(
                str(self.model_path)
            )
            self.data = mujoco.MjData(self.model)

            self.pelvis_body_id = int(
                mujoco.mj_name2id(
                    self.model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    self.pelvis_body_name,
                )
            )
            if self.pelvis_body_id < 0:
                raise ValueError(
                    f"pelvis body not found: {self.pelvis_body_name}"
                )

            left_joint_id = int(
                mujoco.mj_name2id(
                    self.model,
                    mujoco.mjtObj.mjOBJ_JOINT,
                    self.left_ankle_joint_name,
                )
            )
            right_joint_id = int(
                mujoco.mj_name2id(
                    self.model,
                    mujoco.mjtObj.mjOBJ_JOINT,
                    self.right_ankle_joint_name,
                )
            )

            if left_joint_id < 0:
                raise ValueError(
                    f"left ankle joint not found: {self.left_ankle_joint_name}"
                )
            if right_joint_id < 0:
                raise ValueError(
                    f"right ankle joint not found: {self.right_ankle_joint_name}"
                )

            self.left_support_root_body_id = int(
                self.model.jnt_bodyid[left_joint_id]
            )
            self.right_support_root_body_id = int(
                self.model.jnt_bodyid[right_joint_id]
            )

            self.left_support_root_body_name = self._name(
                self.model,
                mujoco.mjtObj.mjOBJ_BODY,
                self.left_support_root_body_id,
            )
            self.right_support_root_body_name = self._name(
                self.model,
                mujoco.mjtObj.mjOBJ_BODY,
                self.right_support_root_body_id,
            )

            self.left_geom_ids = self._collect_collision_geoms(
                self.left_support_root_body_id
            )
            self.right_geom_ids = self._collect_collision_geoms(
                self.right_support_root_body_id
            )

            if not self.left_geom_ids:
                raise ValueError("no left support collision geoms discovered")
            if not self.right_geom_ids:
                raise ValueError("no right support collision geoms discovered")

            self.scalar_joint_qpos_address = {}

            for joint_id in range(int(self.model.njnt)):
                joint_type = int(self.model.jnt_type[joint_id])

                if joint_type not in (
                    int(mujoco.mjtJoint.mjJNT_HINGE),
                    int(mujoco.mjtJoint.mjJNT_SLIDE),
                ):
                    continue

                joint_name = self._name(
                    self.model,
                    mujoco.mjtObj.mjOBJ_JOINT,
                    joint_id,
                )

                if not joint_name:
                    continue

                self.scalar_joint_qpos_address[joint_name] = int(
                    self.model.jnt_qposadr[joint_id]
                )

            self.required_model_joint_names = sorted(
                name
                for name in self.scalar_joint_qpos_address
                if name not in self.zero_assumed_joints
            )

            if not self.required_model_joint_names:
                raise ValueError(
                    "no required articulated model joints discovered"
                )

            self.model_valid = True
            self.model_fault = ""

        except Exception as error:
            self.model_valid = False
            self.model_fault = (
                f"{type(error).__name__}: {error}"
            )
            self.model = None
            self.data = None

    # ======================================================================
    # Geometry helpers
    # ======================================================================

    @staticmethod
    def _ring_points(
        radius_x: float,
        radius_y: float,
        z_value: float,
        count: int = 16,
    ) -> List[np.ndarray]:
        points: List[np.ndarray] = []

        for index in range(count):
            angle = 2.0 * math.pi * float(index) / float(count)
            points.append(
                np.array(
                    [
                        radius_x * math.cos(angle),
                        radius_y * math.sin(angle),
                        z_value,
                    ],
                    dtype=float,
                )
            )

        return points

    def _geom_local_sample_points(
        self,
        geom_id: int,
    ) -> List[np.ndarray]:
        """
        Return conservative boundary samples in the geom-local frame.

        ASIMOV foot support collision geoms are capsules. Box/sphere/cylinder/
        ellipsoid fallbacks are included so model changes fail gracefully.
        """
        if self.model is None:
            return []

        geom_type = int(self.model.geom_type[geom_id])
        size = np.asarray(
            self.model.geom_size[geom_id],
            dtype=float,
        )

        if not np.all(np.isfinite(size)):
            return []

        if geom_type == int(mujoco.mjtGeom.mjGEOM_CAPSULE):
            radius = float(size[0])
            half_length = float(size[1])

            points: List[np.ndarray] = []
            for z_value in (-half_length, half_length):
                points.extend(
                    self._ring_points(
                        radius,
                        radius,
                        z_value,
                        16,
                    )
                )
                points.append(
                    np.array(
                        [0.0, 0.0, z_value - radius],
                        dtype=float,
                    )
                )
                points.append(
                    np.array(
                        [0.0, 0.0, z_value + radius],
                        dtype=float,
                    )
                )
            return points

        if geom_type == int(mujoco.mjtGeom.mjGEOM_CYLINDER):
            radius = float(size[0])
            half_length = float(size[1])

            points = []
            for z_value in (-half_length, half_length):
                points.extend(
                    self._ring_points(
                        radius,
                        radius,
                        z_value,
                        16,
                    )
                )
            return points

        if geom_type == int(mujoco.mjtGeom.mjGEOM_SPHERE):
            radius = float(size[0])
            points = self._ring_points(radius, radius, 0.0, 16)
            points.extend(
                [
                    np.array([0.0, 0.0, -radius], dtype=float),
                    np.array([0.0, 0.0, radius], dtype=float),
                ]
            )
            return points

        if geom_type == int(mujoco.mjtGeom.mjGEOM_ELLIPSOID):
            rx, ry, rz = map(float, size[:3])
            points = self._ring_points(rx, ry, 0.0, 16)
            points.extend(
                [
                    np.array([0.0, 0.0, -rz], dtype=float),
                    np.array([0.0, 0.0, rz], dtype=float),
                ]
            )
            return points

        if geom_type == int(mujoco.mjtGeom.mjGEOM_BOX):
            sx, sy, sz = map(float, size[:3])
            return [
                np.array([x, y, z], dtype=float)
                for x in (-sx, sx)
                for y in (-sy, sy)
                for z in (-sz, sz)
            ]

        # Conservative generic fallback for unsupported collision primitives.
        sx = abs(float(size[0]))
        sy = abs(float(size[1])) if len(size) > 1 else sx
        sz = abs(float(size[2])) if len(size) > 2 else sx

        return [
            np.array([x, y, z], dtype=float)
            for x in (-sx, sx)
            for y in (-sy, sy)
            for z in (-sz, sz)
        ]

    def _build_model_state(
        self,
        message: HumanoidState,
    ) -> None:
        if self.model is None or self.data is None:
            raise RuntimeError("MJCF model/data is unavailable")

        names = [str(name) for name in message.joint_names]
        positions = [float(value) for value in message.position]

        if len(names) != len(positions):
            raise ValueError(
                "HumanoidState joint_names/position length mismatch"
            )

        if len(names) != 25:
            raise ValueError(
                f"expected canonical 25 joints, received {len(names)}"
            )

        if len(set(names)) != len(names):
            raise ValueError("HumanoidState contains duplicate joint names")

        if not finite_sequence(positions):
            raise ValueError("HumanoidState contains non-finite positions")

        by_name = dict(zip(names, positions))

        missing = [
            name
            for name in self.required_model_joint_names
            if name not in by_name
        ]

        if missing:
            raise ValueError(
                "model joints missing from HumanoidState: "
                + ", ".join(missing)
            )

        mujoco.mj_resetData(self.model, self.data)

        for joint_name, qpos_address in (
            self.scalar_joint_qpos_address.items()
        ):
            if joint_name in by_name:
                value = float(by_name[joint_name])
            elif joint_name in self.zero_assumed_joints:
                value = 0.0
            else:
                continue

            self.data.qpos[qpos_address] = value

        mujoco.mj_forward(self.model, self.data)

    def _foot_polygon(
        self,
        geom_ids: Sequence[int],
        level_rotation: np.ndarray,
    ) -> Tuple[List[Point2], float]:
        if self.model is None or self.data is None:
            return [], 0.0

        pelvis_position_world = np.asarray(
            self.data.xpos[self.pelvis_body_id],
            dtype=float,
        )
        pelvis_rotation_world = np.asarray(
            self.data.xmat[self.pelvis_body_id],
            dtype=float,
        ).reshape(3, 3)

        pelvis_rotation_world_inverse = pelvis_rotation_world.T

        candidate_points: List[np.ndarray] = []

        for geom_id in geom_ids:
            geom_position_world = np.asarray(
                self.data.geom_xpos[geom_id],
                dtype=float,
            )
            geom_rotation_world = np.asarray(
                self.data.geom_xmat[geom_id],
                dtype=float,
            ).reshape(3, 3)

            for local_point in self._geom_local_sample_points(geom_id):
                world_point = (
                    geom_position_world
                    + geom_rotation_world @ local_point
                )

                pelvis_point = (
                    pelvis_rotation_world_inverse
                    @ (world_point - pelvis_position_world)
                )

                level_point = level_rotation @ pelvis_point

                if np.all(np.isfinite(level_point)):
                    candidate_points.append(level_point)

        if len(candidate_points) < 3:
            return [], 0.0

        lowest_z = min(
            float(point[2])
            for point in candidate_points
        )

        sole_points = [
            (float(point[0]), float(point[1]))
            for point in candidate_points
            if float(point[2])
            <= lowest_z + self.sole_height_tolerance_m
        ]

        hull = convex_hull(sole_points)
        area, _ = polygon_area_and_centroid(hull)

        return hull, float(area)

    # ======================================================================
    # Input qualification
    # ======================================================================

    def contact_callback(self, message: ContactState) -> None:
        self.received_contact_count += 1

        try:
            source_ns = stamp_to_nanoseconds(message.source_stamp)
        except Exception:
            return

        if source_ns < 0:
            return

        self.latest_contact = message
        self.latest_contact_receipt_ns = (
            self.get_clock().now().nanoseconds
        )

    @staticmethod
    def _support_flags_consistent(
        support_mode: int,
        left_contact: bool,
        right_contact: bool,
    ) -> bool:
        expected = {
            int(ContactState.SUPPORT_LEFT): (True, False),
            int(ContactState.SUPPORT_RIGHT): (False, True),
            int(ContactState.SUPPORT_DOUBLE): (True, True),
            int(ContactState.SUPPORT_FLIGHT): (False, False),
        }

        if support_mode not in expected:
            return support_mode == int(ContactState.SUPPORT_UNKNOWN)

        return (left_contact, right_contact) == expected[support_mode]

    def _qualify_inputs(
        self,
        state: HumanoidState,
        contact: ContactState,
    ) -> Tuple[bool, float, float, str]:
        if not bool(state.joint_state_valid):
            return False, 0.0, 0.0, "HumanoidState joint_state_valid=false"

        if not bool(state.imu_valid):
            return False, 0.0, 0.0, "HumanoidState imu_valid=false"

        if not bool(state.synchronized):
            return False, 0.0, 0.0, "HumanoidState synchronized=false"

        if not bool(contact.synchronized_inputs):
            return False, 0.0, 0.0, "ContactState synchronized_inputs=false"

        if not bool(contact.estimate_valid):
            return False, 0.0, 0.0, "ContactState estimate_valid=false"

        support_mode = int(contact.support_mode)
        left_contact = bool(contact.left_contact)
        right_contact = bool(contact.right_contact)

        if not self._support_flags_consistent(
            support_mode,
            left_contact,
            right_contact,
        ):
            return (
                False,
                0.0,
                0.0,
                "ContactState support mode/contact flags inconsistent",
            )

        state_ns = stamp_to_nanoseconds(state.header.stamp)
        contact_ns = stamp_to_nanoseconds(contact.source_stamp)

        if state_ns <= 0 or contact_ns <= 0:
            return False, 0.0, 0.0, "input source timestamp is zero/invalid"

        input_skew_sec = abs(state_ns - contact_ns) * 1.0e-9

        now_ns = self.get_clock().now().nanoseconds
        source_age_sec = (now_ns - contact_ns) * 1.0e-9

        if input_skew_sec > self.max_input_skew_sec:
            return (
                False,
                source_age_sec,
                input_skew_sec,
                "HumanoidState/ContactState source skew exceeds limit",
            )

        if source_age_sec < -self.future_tolerance_sec:
            return (
                False,
                source_age_sec,
                input_skew_sec,
                "ContactState source timestamp is too far in the future",
            )

        if source_age_sec > self.max_source_age_sec:
            return (
                False,
                source_age_sec,
                input_skew_sec,
                "ContactState source is stale",
            )

        if (
            self.latest_contact_receipt_ns is not None
            and (now_ns - self.latest_contact_receipt_ns) * 1.0e-9
            > self.max_source_age_sec
        ):
            return (
                False,
                source_age_sec,
                input_skew_sec,
                "ContactState receipt is stale",
            )

        return True, source_age_sec, input_skew_sec, "OK"

    # ======================================================================
    # Publication
    # ======================================================================

    def _base_message(
        self,
        state: HumanoidState,
        contact: Optional[ContactState],
    ) -> SupportPolygonState:
        message = SupportPolygonState()

        now = self.get_clock().now()
        message.header.stamp = now.to_msg()
        message.header.frame_id = self.output_frame_id

        self.sequence += 1
        message.sequence = int(self.sequence)

        if contact is not None:
            copy_stamp(message.source_stamp, contact.source_stamp)
            message.support_mode = int(contact.support_mode)
            message.left_contact = bool(contact.left_contact)
            message.right_contact = bool(contact.right_contact)
        else:
            copy_stamp(message.source_stamp, state.header.stamp)
            message.support_mode = int(SupportPolygonState.SUPPORT_UNKNOWN)
            message.left_contact = False
            message.right_contact = False

        message.model_source = str(self.model_path)
        message.left_support_root_body = self.left_support_root_body_name
        message.right_support_root_body = self.right_support_root_body_name

        message.left_foot_geom_count = int(len(self.left_geom_ids))
        message.right_foot_geom_count = int(len(self.right_geom_ids))

        message.robot_model_valid = bool(self.model_valid)

        return message

    def _publish_invalid(
        self,
        state: HumanoidState,
        contact: Optional[ContactState],
        *,
        source_age_sec: float,
        input_skew_sec: float,
        synchronized_inputs: bool,
        status_message: str,
    ) -> None:
        message = self._base_message(state, contact)

        message.source_age_sec = float(
            source_age_sec
            if math.isfinite(source_age_sec)
            else 0.0
        )
        message.input_skew_sec = float(
            input_skew_sec
            if math.isfinite(input_skew_sec)
            else 0.0
        )

        message.left_foot_polygon = Polygon()
        message.right_foot_polygon = Polygon()
        message.support_polygon = Polygon()

        message.centroid = Point()
        message.area_m2 = 0.0
        message.minimum_x = 0.0
        message.maximum_x = 0.0
        message.minimum_y = 0.0
        message.maximum_y = 0.0

        message.left_vertex_count = 0
        message.right_vertex_count = 0
        message.support_vertex_count = 0

        message.synchronized_inputs = bool(synchronized_inputs)
        message.left_polygon_valid = False
        message.right_polygon_valid = False
        message.polygon_valid = False
        message.estimate_valid = False
        message.status_message = str(status_message)

        self.output_publisher.publish(message)

        self.invalid_output_count += 1
        self._record_last(message)

    def state_cache_callback(
        self,
        state: HumanoidState,
    ) -> None:
        self.received_state_count += 1
        self.latest_state = state

    def estimation_timer_callback(self) -> None:
        state = self.latest_state

        if state is None:
            return

        self.process_state(state)

    def process_state(
        self,
        state: HumanoidState,
    ) -> None:

        if not self.configuration_valid:
            self._publish_invalid(
                state,
                self.latest_contact,
                source_age_sec=0.0,
                input_skew_sec=0.0,
                synchronized_inputs=False,
                status_message=(
                    "configuration invalid: "
                    + self.configuration_fault
                ),
            )
            return

        if not self.model_valid:
            self._publish_invalid(
                state,
                self.latest_contact,
                source_age_sec=0.0,
                input_skew_sec=0.0,
                synchronized_inputs=False,
                status_message=(
                    "robot model invalid: "
                    + self.model_fault
                ),
            )
            return

        contact = self.latest_contact
        if contact is None:
            self._publish_invalid(
                state,
                None,
                source_age_sec=0.0,
                input_skew_sec=0.0,
                synchronized_inputs=False,
                status_message="waiting for ContactState",
            )
            return

        try:
            (
                inputs_valid,
                source_age_sec,
                input_skew_sec,
                input_reason,
            ) = self._qualify_inputs(state, contact)
        except Exception as error:
            self._publish_invalid(
                state,
                contact,
                source_age_sec=0.0,
                input_skew_sec=0.0,
                synchronized_inputs=False,
                status_message=(
                    "input qualification failed: "
                    f"{type(error).__name__}: {error}"
                ),
            )
            return

        if not inputs_valid:
            self._publish_invalid(
                state,
                contact,
                source_age_sec=source_age_sec,
                input_skew_sec=input_skew_sec,
                synchronized_inputs=False,
                status_message=input_reason,
            )
            return

        support_mode = int(contact.support_mode)

        # UNKNOWN/FLIGHT intentionally do not produce active support geometry.
        if support_mode in (
            int(ContactState.SUPPORT_UNKNOWN),
            int(ContactState.SUPPORT_FLIGHT),
        ):
            self._publish_invalid(
                state,
                contact,
                source_age_sec=source_age_sec,
                input_skew_sec=input_skew_sec,
                synchronized_inputs=True,
                status_message=(
                    "support mode has no active polygon"
                ),
            )
            return

        try:
            self._build_model_state(state)

            roll, pitch = quaternion_to_roll_pitch(
                state.pelvis_orientation
            )
            level_rotation = pelvis_to_level_rotation(
                roll,
                pitch,
            )

            left_polygon, left_area = self._foot_polygon(
                self.left_geom_ids,
                level_rotation,
            )
            right_polygon, right_area = self._foot_polygon(
                self.right_geom_ids,
                level_rotation,
            )

            left_valid = (
                len(left_polygon) >= 3
                and math.isfinite(left_area)
                and left_area
                >= self.minimum_foot_polygon_area_m2
            )
            right_valid = (
                len(right_polygon) >= 3
                and math.isfinite(right_area)
                and right_area
                >= self.minimum_foot_polygon_area_m2
            )

            if support_mode == int(ContactState.SUPPORT_LEFT):
                active_points = list(left_polygon)
                required_valid = left_valid

            elif support_mode == int(ContactState.SUPPORT_RIGHT):
                active_points = list(right_polygon)
                required_valid = right_valid

            elif support_mode == int(ContactState.SUPPORT_DOUBLE):
                active_points = convex_hull(
                    list(left_polygon)
                    + list(right_polygon)
                )
                required_valid = left_valid and right_valid

            else:
                active_points = []
                required_valid = False

            support_area, centroid = polygon_area_and_centroid(
                active_points
            )

            polygon_valid = bool(
                required_valid
                and len(active_points) >= 3
                and math.isfinite(support_area)
                and support_area
                >= self.minimum_support_polygon_area_m2
                and finite_sequence(centroid)
            )

            if not polygon_valid:
                raise ValueError(
                    "active support polygon is degenerate or below area limit"
                )

            x_values = [point[0] for point in active_points]
            y_values = [point[1] for point in active_points]

            message = self._base_message(state, contact)

            message.source_age_sec = float(source_age_sec)
            message.input_skew_sec = float(input_skew_sec)

            message.left_foot_polygon = make_polygon(left_polygon)
            message.right_foot_polygon = make_polygon(right_polygon)
            message.support_polygon = make_polygon(active_points)

            message.centroid.x = float(centroid[0])
            message.centroid.y = float(centroid[1])
            message.centroid.z = 0.0

            message.area_m2 = float(support_area)
            message.minimum_x = float(min(x_values))
            message.maximum_x = float(max(x_values))
            message.minimum_y = float(min(y_values))
            message.maximum_y = float(max(y_values))

            message.left_vertex_count = int(len(left_polygon))
            message.right_vertex_count = int(len(right_polygon))
            message.support_vertex_count = int(len(active_points))

            message.robot_model_valid = True
            message.synchronized_inputs = True
            message.left_polygon_valid = bool(left_valid)
            message.right_polygon_valid = bool(right_valid)
            message.polygon_valid = True
            message.estimate_valid = True

            support_name = {
                int(ContactState.SUPPORT_LEFT): "LEFT",
                int(ContactState.SUPPORT_RIGHT): "RIGHT",
                int(ContactState.SUPPORT_DOUBLE): "DOUBLE",
            }.get(support_mode, "UNKNOWN")

            message.status_message = (
                f"kinematic support polygon valid: {support_name}"
            )

            self.output_publisher.publish(message)

            self.valid_output_count += 1
            self._record_last(message)

        except Exception as error:
            self._publish_invalid(
                state,
                contact,
                source_age_sec=source_age_sec,
                input_skew_sec=input_skew_sec,
                synchronized_inputs=True,
                status_message=(
                    "support polygon calculation failed: "
                    f"{type(error).__name__}: {error}"
                ),
            )

    def _record_last(
        self,
        message: SupportPolygonState,
    ) -> None:
        self.last_status_message = str(message.status_message)
        self.last_support_mode = int(message.support_mode)
        self.last_source_age_sec = float(message.source_age_sec)
        self.last_input_skew_sec = float(message.input_skew_sec)
        self.last_support_area_m2 = float(message.area_m2)
        self.last_left_vertex_count = int(message.left_vertex_count)
        self.last_right_vertex_count = int(message.right_vertex_count)
        self.last_support_vertex_count = int(message.support_vertex_count)
        self.last_synchronized_inputs = bool(message.synchronized_inputs)
        self.last_polygon_valid = bool(message.polygon_valid)
        self.last_estimate_valid = bool(message.estimate_valid)

        left_points = [
            (float(point.x), float(point.y))
            for point in message.left_foot_polygon.points
        ]
        right_points = [
            (float(point.x), float(point.y))
            for point in message.right_foot_polygon.points
        ]

        self.last_left_area_m2 = (
            polygon_area_and_centroid(left_points)[0]
            if len(left_points) >= 3
            else 0.0
        )
        self.last_right_area_m2 = (
            polygon_area_and_centroid(right_points)[0]
            if len(right_points) >= 3
            else 0.0
        )

    # ======================================================================
    # Reset and diagnostics
    # ======================================================================

    def reset_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        del request

        self.latest_contact = None
        self.latest_contact_receipt_ns = None
        self.latest_state = None

        self.sequence = 0
        self.received_state_count = 0
        self.received_contact_count = 0
        self.valid_output_count = 0
        self.invalid_output_count = 0
        self.reset_count += 1

        self.last_status_message = "reset complete; waiting for inputs"
        self.last_support_mode = int(SupportPolygonState.SUPPORT_UNKNOWN)
        self.last_source_age_sec = 0.0
        self.last_input_skew_sec = 0.0
        self.last_left_area_m2 = 0.0
        self.last_right_area_m2 = 0.0
        self.last_support_area_m2 = 0.0
        self.last_left_vertex_count = 0
        self.last_right_vertex_count = 0
        self.last_support_vertex_count = 0
        self.last_synchronized_inputs = False
        self.last_polygon_valid = False
        self.last_estimate_valid = False

        if self.model is not None and self.data is not None:
            mujoco.mj_resetData(self.model, self.data)

        response.success = True
        response.message = (
            "support_polygon_estimator runtime history reset"
        )
        return response

    @staticmethod
    def diagnostic_value(
        key: str,
        value,
    ) -> KeyValue:
        item = KeyValue()
        item.key = str(key)
        item.value = str(value)
        return item

    def publish_diagnostics(self) -> None:
        diagnostic_array = DiagnosticArray()
        diagnostic_array.header.stamp = self.get_clock().now().to_msg()

        status = DiagnosticStatus()
        status.name = "support_polygon_estimator"
        status.hardware_id = "ASIMOV_v1"

        if not self.configuration_valid or not self.model_valid:
            status.level = DiagnosticStatus.ERROR
            status.message = (
                self.configuration_fault
                if not self.configuration_valid
                else self.model_fault
            )
        elif self.last_estimate_valid:
            status.level = DiagnosticStatus.OK
            status.message = self.last_status_message
        else:
            status.level = DiagnosticStatus.WARN
            status.message = self.last_status_message

        status.values = [
            self.diagnostic_value(
                "configuration_valid",
                self.configuration_valid,
            ),
            self.diagnostic_value(
                "robot_model_valid",
                self.model_valid,
            ),
            self.diagnostic_value(
                "model_source",
                self.model_path,
            ),
            self.diagnostic_value(
                "left_support_root_body",
                self.left_support_root_body_name,
            ),
            self.diagnostic_value(
                "right_support_root_body",
                self.right_support_root_body_name,
            ),
            self.diagnostic_value(
                "left_foot_geom_count",
                len(self.left_geom_ids),
            ),
            self.diagnostic_value(
                "right_foot_geom_count",
                len(self.right_geom_ids),
            ),
            self.diagnostic_value(
                "received_state_count",
                self.received_state_count,
            ),
            self.diagnostic_value(
                "received_contact_count",
                self.received_contact_count,
            ),
            self.diagnostic_value(
                "valid_output_count",
                self.valid_output_count,
            ),
            self.diagnostic_value(
                "invalid_output_count",
                self.invalid_output_count,
            ),
            self.diagnostic_value(
                "reset_count",
                self.reset_count,
            ),
            self.diagnostic_value(
                "support_mode",
                self.last_support_mode,
            ),
            self.diagnostic_value(
                "source_age_sec",
                self.last_source_age_sec,
            ),
            self.diagnostic_value(
                "input_skew_sec",
                self.last_input_skew_sec,
            ),
            self.diagnostic_value(
                "left_area_m2",
                self.last_left_area_m2,
            ),
            self.diagnostic_value(
                "right_area_m2",
                self.last_right_area_m2,
            ),
            self.diagnostic_value(
                "support_area_m2",
                self.last_support_area_m2,
            ),
            self.diagnostic_value(
                "left_vertex_count",
                self.last_left_vertex_count,
            ),
            self.diagnostic_value(
                "right_vertex_count",
                self.last_right_vertex_count,
            ),
            self.diagnostic_value(
                "support_vertex_count",
                self.last_support_vertex_count,
            ),
            self.diagnostic_value(
                "synchronized_inputs",
                self.last_synchronized_inputs,
            ),
            self.diagnostic_value(
                "polygon_valid",
                self.last_polygon_valid,
            ),
            self.diagnostic_value(
                "estimate_valid",
                self.last_estimate_valid,
            ),
        ]

        diagnostic_array.status.append(status)
        self.diagnostic_publisher.publish(diagnostic_array)


def main(args=None) -> None:
    """Run the estimator until ROS shutdown."""
    rclpy.init(args=args)

    node: Optional[SupportPolygonEstimator] = None

    try:
        node = SupportPolygonEstimator()
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        if node is not None:
            node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
