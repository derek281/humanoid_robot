#!/usr/bin/env python3

"""
Kinematic foot-support polygon estimator for ASIMOV v1.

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
1. The canonical MJCF is used only as a rigid-body kinematics backend.
2. No live MuJoCo ground-truth state is consumed.
3. No mandatory foot F/T, force-z, wrench, or CoP subscription exists.
4. ContactState decides which foot polygons are active.
5. UNKNOWN and FLIGHT support modes produce an invalid empty support polygon.
6. Static CoM stability margin is intentionally deferred to Section 05-06.12.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import mujoco
import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from diagnostic_msgs.msg import (
    DiagnosticArray,
    DiagnosticStatus,
    KeyValue,
)
from geometry_msgs.msg import Point, Point32, Polygon
from humanoid_control_msgs.msg import (
    ContactState,
    HumanoidState,
    SupportPolygonState,
)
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
        (point_a[0] - origin[0])
        * (point_b[1] - origin[1])
        - (point_a[1] - origin[1])
        * (point_b[0] - origin[0])
    )


def convex_hull(points: Sequence[Point2]) -> List[Point2]:
    """
    Return a counter-clockwise convex hull.

    The monotonic-chain algorithm is used to avoid adding another geometry
    dependency to the mandatory runtime path.
    """

    unique_points = sorted(
        {
            (
                round(float(x_value), 9),
                round(float(y_value), 9),
            )
            for x_value, y_value in points
            if math.isfinite(float(x_value))
            and math.isfinite(float(y_value))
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

    centroid_x = (
        centroid_x_numerator
        / (3.0 * twice_area)
    )
    centroid_y = (
        centroid_y_numerator
        / (3.0 * twice_area)
    )

    return area, (centroid_x, centroid_y)


def make_polygon(points: Sequence[Point2]) -> Polygon:
    """Convert two-dimensional points to geometry_msgs/Polygon."""

    polygon = Polygon()

    for x_value, y_value in points:
        point = Point32()
        point.x = float(x_value)
        point.y = float(y_value)
        point.z = 0.0

        polygon.points.append(point)

    return polygon


def pelvis_to_level_rotation(
    roll: float,
    pitch: float,
) -> np.ndarray:
    """
    Return the rotation from pelvis coordinates to pelvis_level.

    pelvis_level shares the pelvis origin and heading, but removes the roll
    and pitch displacement relative to gravity.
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
    """Generate the active support polygon from kinematics and contact."""

    def __init__(self) -> None:
        super().__init__('support_polygon_estimator')

        # --------------------------------------------------------------
        # ROS topic and frame parameters.
        # --------------------------------------------------------------
        self.declare_parameter(
            'humanoid_state_topic',
            '/humanoid/state/synchronized',
        )

        self.declare_parameter(
            'contact_state_topic',
            '/humanoid/state/contact',
        )

        self.declare_parameter(
            'output_topic',
            '/humanoid/state/support_polygon',
        )

        self.declare_parameter(
            'output_frame_id',
            'pelvis_level',
        )

        # --------------------------------------------------------------
        # Canonical model parameters.
        # --------------------------------------------------------------
        self.declare_parameter(
            'model_path',
            '/home/member1/robot_project/humanoid_robot/ros2_ws/'
            'src/humanoid_mujoco/models/asimo/xmls/'
            'asimov_integration.xml',
        )

        self.declare_parameter(
            'pelvis_body_name',
            'pelvis_link',
        )

        self.declare_parameter(
            'left_ankle_joint_name',
            'left_ankle_roll_joint',
        )

        self.declare_parameter(
            'right_ankle_joint_name',
            'right_ankle_roll_joint',
        )

        self.declare_parameter(
            'zero_assumed_joints',
            [
                'left_toe_joint',
                'right_toe_joint',
            ],
        )

        # --------------------------------------------------------------
        # Timing and geometry validation parameters.
        # --------------------------------------------------------------
        self.declare_parameter(
            'max_input_skew_sec',
            0.020,
        )

        self.declare_parameter(
            'max_source_age_sec',
            0.150,
        )

        self.declare_parameter(
            'future_tolerance_sec',
            0.010,
        )

        self.declare_parameter(
            'sole_height_tolerance_m',
            0.040,
        )

        self.declare_parameter(
            'minimum_foot_polygon_area_m2',
            0.0005,
        )

        self.declare_parameter(
            'minimum_support_polygon_area_m2',
            0.0010,
        )

        self.declare_parameter(
            'diagnostic_rate_hz',
            10.0,
        )

        self.humanoid_state_topic = str(
            self.get_parameter(
                'humanoid_state_topic'
            ).value
        )

        self.contact_state_topic = str(
            self.get_parameter(
                'contact_state_topic'
            ).value
        )

        self.output_topic = str(
            self.get_parameter(
                'output_topic'
            ).value
        )

        self.output_frame_id = str(
            self.get_parameter(
                'output_frame_id'
            ).value
        )

        self.model_path = Path(
            str(
                self.get_parameter(
                    'model_path'
                ).value
            )
        ).expanduser()

        self.pelvis_body_name = str(
            self.get_parameter(
                'pelvis_body_name'
            ).value
        )

        self.left_ankle_joint_name = str(
            self.get_parameter(
                'left_ankle_joint_name'
            ).value
        )

        self.right_ankle_joint_name = str(
            self.get_parameter(
                'right_ankle_joint_name'
            ).value
        )

        self.zero_assumed_joints = {
            str(name)
            for name in self.get_parameter(
                'zero_assumed_joints'
            ).value
        }

        self.max_input_skew_sec = float(
            self.get_parameter(
                'max_input_skew_sec'
            ).value
        )

        self.max_source_age_sec = float(
            self.get_parameter(
                'max_source_age_sec'
            ).value
        )

        self.future_tolerance_sec = float(
            self.get_parameter(
                'future_tolerance_sec'
            ).value
        )

        self.sole_height_tolerance_m = float(
            self.get_parameter(
                'sole_height_tolerance_m'
            ).value
        )

        self.minimum_foot_polygon_area_m2 = float(
            self.get_parameter(
                'minimum_foot_polygon_area_m2'
            ).value
        )

        self.minimum_support_polygon_area_m2 = float(
            self.get_parameter(
                'minimum_support_polygon_area_m2'
            ).value
        )

        self.diagnostic_rate_hz = float(
            self.get_parameter(
                'diagnostic_rate_hz'
            ).value
        )

        # --------------------------------------------------------------
        # Validate configuration before opening ROS interfaces.
        # --------------------------------------------------------------
        configuration_errors: List[str] = []

        if not self.humanoid_state_topic:
            configuration_errors.append(
                'humanoid_state_topic is empty'
            )

        if not self.contact_state_topic:
            configuration_errors.append(
                'contact_state_topic is empty'
            )

        if not self.output_topic:
            configuration_errors.append(
                'output_topic is empty'
            )

        if not self.output_frame_id:
            configuration_errors.append(
                'output_frame_id is empty'
            )

        if self.max_input_skew_sec < 0.0:
            configuration_errors.append(
                'max_input_skew_sec cannot be negative'
            )

        if self.max_source_age_sec <= 0.0:
            configuration_errors.append(
                'max_source_age_sec must be positive'
            )

        if self.sole_height_tolerance_m <= 0.0:
            configuration_errors.append(
                'sole_height_tolerance_m must be positive'
            )

        if self.minimum_foot_polygon_area_m2 <= 0.0:
            configuration_errors.append(
                'minimum_foot_polygon_area_m2 '
                'must be positive'
            )

        if self.minimum_support_polygon_area_m2 <= 0.0:
            configuration_errors.append(
                'minimum_support_polygon_area_m2 '
                'must be positive'
            )

        if self.diagnostic_rate_hz <= 0.0:
            configuration_errors.append(
                'diagnostic_rate_hz must be positive'
            )

        self.configuration_valid = (
            not configuration_errors
        )

        self.configuration_fault = '; '.join(
            configuration_errors
        )

        # --------------------------------------------------------------
        # Model fields are initialized before parsing so model failures
        # produce explicit invalid output instead of a node crash.
        # --------------------------------------------------------------
        self.model: Optional[mujoco.MjModel] = None
        self.data: Optional[mujoco.MjData] = None

        self.model_valid = False
        self.model_fault = 'Model not loaded'

        self.pelvis_body_id = -1

        self.left_support_root_body_id = -1
        self.right_support_root_body_id = -1

        self.left_support_root_body_name = ''
        self.right_support_root_body_name = ''

        self.left_geom_ids: List[int] = []
        self.right_geom_ids: List[int] = []

        self.local_geom_points: Dict[
            int,
            np.ndarray,
        ] = {}

        self.scalar_joint_qpos_address: Dict[
            str,
            int,
        ] = {}

        self.required_model_joint_names: List[str] = []

        if self.configuration_valid:
            self.load_model()

        # --------------------------------------------------------------
        # ROS interfaces.
        # --------------------------------------------------------------
        state_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=20,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        diagnostic_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )

        self.humanoid_subscription = (
            self.create_subscription(
                HumanoidState,
                self.humanoid_state_topic,
                self.humanoid_state_callback,
                state_qos,
            )
        )

        self.contact_subscription = (
            self.create_subscription(
                ContactState,
                self.contact_state_topic,
                self.contact_state_callback,
                state_qos,
            )
        )

        self.output_publisher = self.create_publisher(
            SupportPolygonState,
            self.output_topic,
            state_qos,
        )

        self.diagnostic_publisher = (
            self.create_publisher(
                DiagnosticArray,
                '/diagnostics',
                diagnostic_qos,
            )
        )

        self.reset_service = self.create_service(
            Trigger,
            '~/reset',
            self.reset_callback,
        )

        self.diagnostic_timer = self.create_timer(
            1.0
            / max(
                self.diagnostic_rate_hz,
                1.0e-6,
            ),
            self.publish_diagnostics,
        )

        # --------------------------------------------------------------
        # Runtime state.
        # --------------------------------------------------------------
        self.latest_humanoid_state: Optional[
            HumanoidState
        ] = None

        self.sequence = 0

        self.last_source_age_sec = math.nan
        self.last_input_skew_sec = math.nan

        self.last_left_area_m2 = math.nan
        self.last_right_area_m2 = math.nan
        self.last_support_area_m2 = math.nan

        self.last_support_mode = (
            ContactState.SUPPORT_UNKNOWN
        )

        self.last_synchronized_inputs = False
        self.last_polygon_valid = False
        self.last_estimate_valid = False

        self.last_status_message = (
            self.initial_status_message()
        )

        if (
            self.configuration_valid
            and self.model_valid
        ):
            self.get_logger().info(
                'Started support-polygon estimator: '
                'MJCF kinematics + ContactState, '
                f'left root='
                f'{self.left_support_root_body_name} '
                f'({len(self.left_geom_ids)} geoms), '
                f'right root='
                f'{self.right_support_root_body_name} '
                f'({len(self.right_geom_ids)} geoms), '
                'no F/T feedback.'
            )
        else:
            self.get_logger().error(
                self.last_status_message
            )

    def initial_status_message(self) -> str:
        """Return the current startup status."""

        if not self.configuration_valid:
            return (
                'Configuration fault: '
                f'{self.configuration_fault}'
            )

        if not self.model_valid:
            return (
                'Model fault: '
                f'{self.model_fault}'
            )

        return (
            'Waiting for HumanoidState '
            'and ContactState'
        )

    def object_name(
        self,
        object_type,
        object_id: int,
    ) -> str:
        """Return a compiled MuJoCo object name."""

        assert self.model is not None

        value = mujoco.mj_id2name(
            self.model,
            object_type,
            int(object_id),
        )

        return value or ''

    def subtree_body_ids(
        self,
        root_body_id: int,
    ) -> List[int]:
        """Return the root and every descendant body ID."""

        assert self.model is not None

        body_ids: List[int] = []

        for body_id in range(
            int(self.model.nbody)
        ):
            current_body_id = body_id

            while current_body_id > 0:
                if current_body_id == root_body_id:
                    body_ids.append(body_id)
                    break

                current_body_id = int(
                    self.model.body_parentid[
                        current_body_id
                    ]
                )

        if (
            root_body_id == 0
            and 0 not in body_ids
        ):
            body_ids.insert(0, 0)

        elif root_body_id not in body_ids:
            body_ids.insert(0, root_body_id)

        return sorted(set(body_ids))

    def select_support_geoms(
        self,
        root_body_id: int,
    ) -> List[int]:
        """
        Select support geometry below an ankle joint.

        Collision-enabled geoms are preferred. If the model does not use
        MuJoCo collision masks, all non-plane geoms in the subtree are used.
        """

        assert self.model is not None

        body_ids = set(
            self.subtree_body_ids(
                root_body_id
            )
        )

        non_plane_geoms: List[int] = []
        collision_geoms: List[int] = []

        for geom_id in range(
            int(self.model.ngeom)
        ):
            if int(
                self.model.geom_bodyid[geom_id]
            ) not in body_ids:
                continue

            if int(
                self.model.geom_type[geom_id]
            ) == int(
                mujoco.mjtGeom.mjGEOM_PLANE
            ):
                continue

            non_plane_geoms.append(geom_id)

            if (
                int(
                    self.model.geom_contype[
                        geom_id
                    ]
                ) != 0
                or int(
                    self.model.geom_conaffinity[
                        geom_id
                    ]
                ) != 0
            ):
                collision_geoms.append(geom_id)

        if collision_geoms:
            return collision_geoms

        return non_plane_geoms

    def local_bounding_points(
        self,
        geom_id: int,
    ) -> np.ndarray:
        """
        Return conservative local points for one geom.

        Eight local bounding-box corners are sufficient for support-foot
        footprint extraction and avoid processing complete mesh vertices
        during every 200-Hz callback.
        """

        assert self.model is not None

        geom_type = int(
            self.model.geom_type[geom_id]
        )

        size = np.asarray(
            self.model.geom_size[geom_id],
            dtype=float,
        )

        center = np.zeros(
            3,
            dtype=float,
        )

        if geom_type == int(
            mujoco.mjtGeom.mjGEOM_BOX
        ):
            half_extents = np.abs(size[:3])

        elif geom_type == int(
            mujoco.mjtGeom.mjGEOM_SPHERE
        ):
            half_extents = np.array(
                [
                    size[0],
                    size[0],
                    size[0],
                ],
                dtype=float,
            )

        elif geom_type == int(
            mujoco.mjtGeom.mjGEOM_ELLIPSOID
        ):
            half_extents = np.abs(size[:3])

        elif geom_type == int(
            mujoco.mjtGeom.mjGEOM_CYLINDER
        ):
            half_extents = np.array(
                [
                    size[0],
                    size[0],
                    size[1],
                ],
                dtype=float,
            )

        elif geom_type == int(
            mujoco.mjtGeom.mjGEOM_CAPSULE
        ):
            half_extents = np.array(
                [
                    size[0],
                    size[0],
                    size[0] + size[1],
                ],
                dtype=float,
            )

        elif geom_type == int(
            mujoco.mjtGeom.mjGEOM_MESH
        ):
            mesh_id = int(
                self.model.geom_dataid[
                    geom_id
                ]
            )

            if mesh_id < 0:
                raise ValueError(
                    f'Mesh geom {geom_id} '
                    'has no mesh data ID'
                )

            vertex_address = int(
                self.model.mesh_vertadr[
                    mesh_id
                ]
            )

            vertex_count = int(
                self.model.mesh_vertnum[
                    mesh_id
                ]
            )

            if vertex_count <= 0:
                raise ValueError(
                    f'Mesh geom {geom_id} '
                    'contains no vertices'
                )

            vertices = np.asarray(
                self.model.mesh_vert[
                    vertex_address:
                    vertex_address + vertex_count
                ],
                dtype=float,
            )

            minimum = np.min(
                vertices,
                axis=0,
            )

            maximum = np.max(
                vertices,
                axis=0,
            )

            center = 0.5 * (
                minimum + maximum
            )

            half_extents = 0.5 * (
                maximum - minimum
            )

        else:
            # Fail-conservative fallback for uncommon geom types.
            radius = float(
                self.model.geom_rbound[
                    geom_id
                ]
            )

            if (
                not math.isfinite(radius)
                or radius <= 0.0
            ):
                raise ValueError(
                    f'Unsupported geom {geom_id} '
                    'has no finite bound'
                )

            half_extents = np.array(
                [
                    radius,
                    radius,
                    radius,
                ],
                dtype=float,
            )

        if not finite_sequence(center):
            raise ValueError(
                f'Geom {geom_id} has '
                'non-finite bound center'
            )

        if not finite_sequence(half_extents):
            raise ValueError(
                f'Geom {geom_id} has '
                'non-finite half extents'
            )

        if np.any(half_extents <= 0.0):
            raise ValueError(
                f'Geom {geom_id} has '
                'non-positive half extents'
            )

        corners: List[np.ndarray] = []

        for x_sign in (-1.0, 1.0):
            for y_sign in (-1.0, 1.0):
                for z_sign in (-1.0, 1.0):
                    corners.append(
                        center
                        + np.array(
                            [
                                x_sign
                                * half_extents[0],
                                y_sign
                                * half_extents[1],
                                z_sign
                                * half_extents[2],
                            ],
                            dtype=float,
                        )
                    )

        return np.asarray(
            corners,
            dtype=float,
        )

    def load_model(self) -> None:
        """Load and audit the canonical MJCF model."""

        try:
            if not self.model_path.is_file():
                raise FileNotFoundError(
                    'Model file does not exist: '
                    f'{self.model_path}'
                )

            self.model = (
                mujoco.MjModel.from_xml_path(
                    str(self.model_path)
                )
            )

            self.data = mujoco.MjData(
                self.model
            )

            self.pelvis_body_id = int(
                mujoco.mj_name2id(
                    self.model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    self.pelvis_body_name,
                )
            )

            if self.pelvis_body_id < 0:
                raise ValueError(
                    'Required pelvis body is missing: '
                    f'{self.pelvis_body_name}'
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
                    'Left ankle joint is missing: '
                    f'{self.left_ankle_joint_name}'
                )

            if right_joint_id < 0:
                raise ValueError(
                    'Right ankle joint is missing: '
                    f'{self.right_ankle_joint_name}'
                )

            self.left_support_root_body_id = int(
                self.model.jnt_bodyid[
                    left_joint_id
                ]
            )

            self.right_support_root_body_id = int(
                self.model.jnt_bodyid[
                    right_joint_id
                ]
            )

            self.left_support_root_body_name = (
                self.object_name(
                    mujoco.mjtObj.mjOBJ_BODY,
                    self.left_support_root_body_id,
                )
            )

            self.right_support_root_body_name = (
                self.object_name(
                    mujoco.mjtObj.mjOBJ_BODY,
                    self.right_support_root_body_id,
                )
            )

            self.left_geom_ids = (
                self.select_support_geoms(
                    self.left_support_root_body_id
                )
            )

            self.right_geom_ids = (
                self.select_support_geoms(
                    self.right_support_root_body_id
                )
            )

            if not self.left_geom_ids:
                raise ValueError(
                    'No usable left-foot '
                    'support geometry was found'
                )

            if not self.right_geom_ids:
                raise ValueError(
                    'No usable right-foot '
                    'support geometry was found'
                )

            self.local_geom_points = {}

            for geom_id in sorted(
                set(
                    self.left_geom_ids
                    + self.right_geom_ids
                )
            ):
                self.local_geom_points[
                    geom_id
                ] = self.local_bounding_points(
                    geom_id
                )

            self.scalar_joint_qpos_address = {}
            self.required_model_joint_names = []

            for joint_id in range(
                int(self.model.njnt)
            ):
                joint_type = int(
                    self.model.jnt_type[
                        joint_id
                    ]
                )

                if joint_type not in (
                    int(
                        mujoco.mjtJoint.mjJNT_HINGE
                    ),
                    int(
                        mujoco.mjtJoint.mjJNT_SLIDE
                    ),
                ):
                    continue

                joint_name = self.object_name(
                    mujoco.mjtObj.mjOBJ_JOINT,
                    joint_id,
                )

                if not joint_name:
                    continue

                self.scalar_joint_qpos_address[
                    joint_name
                ] = int(
                    self.model.jnt_qposadr[
                        joint_id
                    ]
                )

                if (
                    joint_name
                    not in self.zero_assumed_joints
                ):
                    self.required_model_joint_names.append(
                        joint_name
                    )

            self.model_valid = True
            self.model_fault = ''

        except Exception as exception:
            self.model = None
            self.data = None

            self.model_valid = False

            self.model_fault = (
                f'{type(exception).__name__}: '
                f'{exception}'
            )

    def humanoid_source_stamp(
        self,
        message: HumanoidState,
    ):
        """Use the synchronized IMU stamp with header fallback."""

        if stamp_to_nanoseconds(
            message.imu_stamp
        ) > 0:
            return message.imu_stamp

        return message.header.stamp

    def validate_inputs(
        self,
        humanoid_state: HumanoidState,
        contact_state: ContactState,
    ) -> Tuple[
        bool,
        str,
        float,
        float,
    ]:
        """Validate timestamps, state flags, arrays, and contact mode."""

        if not self.configuration_valid:
            return (
                False,
                'Configuration fault: '
                f'{self.configuration_fault}',
                math.nan,
                math.nan,
            )

        if not self.model_valid:
            return (
                False,
                'Model fault: '
                f'{self.model_fault}',
                math.nan,
                math.nan,
            )

        if not humanoid_state.synchronized:
            return (
                False,
                'HumanoidState synchronized '
                'flag is false',
                math.nan,
                math.nan,
            )

        if not humanoid_state.joint_state_valid:
            return (
                False,
                'HumanoidState joint state '
                'is invalid',
                math.nan,
                math.nan,
            )

        if not contact_state.synchronized_inputs:
            return (
                False,
                'ContactState synchronized_inputs '
                'flag is false',
                math.nan,
                math.nan,
            )

        if not contact_state.estimate_valid:
            return (
                False,
                'ContactState estimate is invalid',
                math.nan,
                math.nan,
            )

        if (
            len(humanoid_state.joint_names)
            != len(humanoid_state.position)
        ):
            return (
                False,
                'Joint-name and position arrays '
                'have different lengths',
                math.nan,
                math.nan,
            )

        if not finite_sequence(
            humanoid_state.position
        ):
            return (
                False,
                'Joint position contains '
                'a non-finite value',
                math.nan,
                math.nan,
            )

        if not finite_sequence(
            [
                contact_state.pelvis_roll,
                contact_state.pelvis_pitch,
            ]
        ):
            return (
                False,
                'ContactState pelvis roll '
                'or pitch is non-finite',
                math.nan,
                math.nan,
            )

        humanoid_source_ns = (
            stamp_to_nanoseconds(
                self.humanoid_source_stamp(
                    humanoid_state
                )
            )
        )

        contact_source_ns = (
            stamp_to_nanoseconds(
                contact_state.source_stamp
            )
        )

        if (
            humanoid_source_ns <= 0
            or contact_source_ns <= 0
        ):
            return (
                False,
                'Input source timestamp is zero',
                math.nan,
                math.nan,
            )

        input_skew_sec = abs(
            humanoid_source_ns
            - contact_source_ns
        ) * 1.0e-9

        if (
            input_skew_sec
            > self.max_input_skew_sec
        ):
            return (
                False,
                'Input timestamp skew is too large: '
                f'{input_skew_sec:.6f} s',
                math.nan,
                input_skew_sec,
            )

        now_ns = int(
            self.get_clock().now().nanoseconds
        )

        source_age_sec = (
            now_ns - contact_source_ns
        ) * 1.0e-9

        if (
            source_age_sec
            < -self.future_tolerance_sec
        ):
            return (
                False,
                'Contact source timestamp is '
                'too far in the future: '
                f'{source_age_sec:.6f} s',
                source_age_sec,
                input_skew_sec,
            )

        if (
            source_age_sec
            > self.max_source_age_sec
        ):
            return (
                False,
                'Contact source is stale: '
                f'{source_age_sec:.6f} s',
                source_age_sec,
                input_skew_sec,
            )

        support_mode = int(
            contact_state.support_mode
        )

        if support_mode == int(
            ContactState.SUPPORT_LEFT
        ):
            contact_flags_consistent = (
                contact_state.left_contact
                and not contact_state.right_contact
            )

        elif support_mode == int(
            ContactState.SUPPORT_RIGHT
        ):
            contact_flags_consistent = (
                contact_state.right_contact
                and not contact_state.left_contact
            )

        elif support_mode == int(
            ContactState.SUPPORT_DOUBLE
        ):
            contact_flags_consistent = (
                contact_state.left_contact
                and contact_state.right_contact
            )

        else:
            return (
                False,
                'Support mode is UNKNOWN or FLIGHT; '
                'no support polygon is valid',
                source_age_sec,
                input_skew_sec,
            )

        if not contact_flags_consistent:
            return (
                False,
                'Contact flags are inconsistent '
                'with the committed support mode',
                source_age_sec,
                input_skew_sec,
            )

        return (
            True,
            'Inputs valid',
            source_age_sec,
            input_skew_sec,
        )

    def apply_joint_positions(
        self,
        message: HumanoidState,
    ) -> Tuple[bool, str]:
        """Map canonical joint positions into MuJoCo qpos."""

        assert self.model is not None
        assert self.data is not None

        positions_by_name = {
            str(name): float(position)
            for name, position in zip(
                message.joint_names,
                message.position,
            )
        }

        missing_required = [
            joint_name
            for joint_name
            in self.required_model_joint_names
            if joint_name
            not in positions_by_name
        ]

        if missing_required:
            return (
                False,
                'Missing required model joints: '
                + ', '.join(missing_required),
            )

        self.data.qpos[:] = self.model.qpos0

        for (
            joint_name,
            qpos_address,
        ) in self.scalar_joint_qpos_address.items():
            if joint_name in positions_by_name:
                self.data.qpos[
                    qpos_address
                ] = positions_by_name[
                    joint_name
                ]

            elif (
                joint_name
                in self.zero_assumed_joints
            ):
                self.data.qpos[
                    qpos_address
                ] = 0.0

        mujoco.mj_forward(
            self.model,
            self.data,
        )

        return (
            True,
            'Kinematic joint state applied',
        )

    def foot_polygon(
        self,
        geom_ids: Sequence[int],
        level_rotation: np.ndarray,
    ) -> Tuple[List[Point2], float]:
        """
        Project the lowest support geometry into pelvis_level.

        Points more than sole_height_tolerance_m above the lowest geometry
        point are discarded to prevent ankle or lower-leg geometry from
        expanding the foot support surface.
        """

        assert self.data is not None

        pelvis_position_world = np.asarray(
            self.data.xpos[
                self.pelvis_body_id
            ],
            dtype=float,
        )

        pelvis_rotation_world = np.asarray(
            self.data.xmat[
                self.pelvis_body_id
            ],
            dtype=float,
        ).reshape(3, 3)

        level_points: List[np.ndarray] = []

        for geom_id in geom_ids:
            geom_position_world = np.asarray(
                self.data.geom_xpos[geom_id],
                dtype=float,
            )

            geom_rotation_world = np.asarray(
                self.data.geom_xmat[geom_id],
                dtype=float,
            ).reshape(3, 3)

            for local_point in (
                self.local_geom_points[geom_id]
            ):
                point_world = (
                    geom_position_world
                    + geom_rotation_world
                    @ local_point
                )

                point_pelvis = (
                    pelvis_rotation_world.T
                    @ (
                        point_world
                        - pelvis_position_world
                    )
                )

                point_level = (
                    level_rotation
                    @ point_pelvis
                )

                level_points.append(
                    point_level
                )

        if not level_points:
            return [], 0.0

        minimum_z = min(
            float(point[2])
            for point in level_points
        )

        sole_points = [
            (
                float(point[0]),
                float(point[1]),
            )
            for point in level_points
            if float(point[2])
            <= (
                minimum_z
                + self.sole_height_tolerance_m
            )
        ]

        hull = convex_hull(
            sole_points
        )

        area, _ = polygon_area_and_centroid(
            hull
        )

        return hull, area

    def invalid_message(
        self,
        contact_state: ContactState,
        status_message: str,
        source_age_sec: float,
        input_skew_sec: float,
    ) -> SupportPolygonState:
        """Build a fail-closed invalid output."""

        output = SupportPolygonState()

        output.header.stamp = (
            self.get_clock().now().to_msg()
        )

        output.header.frame_id = (
            self.output_frame_id
        )

        self.sequence += 1
        output.sequence = self.sequence

        copy_stamp(
            output.source_stamp,
            contact_state.source_stamp,
        )

        output.source_age_sec = float(
            source_age_sec
        )

        output.input_skew_sec = float(
            input_skew_sec
        )

        output.support_mode = int(
            contact_state.support_mode
        )

        output.left_contact = bool(
            contact_state.left_contact
        )

        output.right_contact = bool(
            contact_state.right_contact
        )

        output.centroid.x = math.nan
        output.centroid.y = math.nan
        output.centroid.z = 0.0

        output.area_m2 = math.nan
        output.minimum_x = math.nan
        output.maximum_x = math.nan
        output.minimum_y = math.nan
        output.maximum_y = math.nan

        output.model_source = str(
            self.model_path
        )

        output.left_support_root_body = (
            self.left_support_root_body_name
        )

        output.right_support_root_body = (
            self.right_support_root_body_name
        )

        output.left_foot_geom_count = len(
            self.left_geom_ids
        )

        output.right_foot_geom_count = len(
            self.right_geom_ids
        )

        output.robot_model_valid = (
            self.model_valid
        )

        output.synchronized_inputs = False
        output.left_polygon_valid = False
        output.right_polygon_valid = False
        output.polygon_valid = False
        output.estimate_valid = False

        output.status_message = status_message

        return output

    def humanoid_state_callback(
        self,
        message: HumanoidState,
    ) -> None:
        """Store the newest synchronized joint-state snapshot."""

        self.latest_humanoid_state = message

    def contact_state_callback(
        self,
        contact_state: ContactState,
    ) -> None:
        """Generate the active support polygon."""

        if self.latest_humanoid_state is None:
            output = self.invalid_message(
                contact_state,
                'Waiting for HumanoidState',
                math.nan,
                math.nan,
            )

            self.output_publisher.publish(
                output
            )

            self.update_last_state(
                output,
                math.nan,
                math.nan,
                math.nan,
            )

            return

        (
            inputs_valid,
            input_status,
            source_age_sec,
            input_skew_sec,
        ) = self.validate_inputs(
            self.latest_humanoid_state,
            contact_state,
        )

        if not inputs_valid:
            output = self.invalid_message(
                contact_state,
                input_status,
                source_age_sec,
                input_skew_sec,
            )

            self.output_publisher.publish(
                output
            )

            self.update_last_state(
                output,
                math.nan,
                math.nan,
                math.nan,
            )

            return

        (
            kinematics_valid,
            kinematics_status,
        ) = self.apply_joint_positions(
            self.latest_humanoid_state
        )

        if not kinematics_valid:
            output = self.invalid_message(
                contact_state,
                kinematics_status,
                source_age_sec,
                input_skew_sec,
            )

            self.output_publisher.publish(
                output
            )

            self.update_last_state(
                output,
                math.nan,
                math.nan,
                math.nan,
            )

            return

        level_rotation = pelvis_to_level_rotation(
            float(
                contact_state.pelvis_roll
            ),
            float(
                contact_state.pelvis_pitch
            ),
        )

        left_hull, left_area = (
            self.foot_polygon(
                self.left_geom_ids,
                level_rotation,
            )
        )

        right_hull, right_area = (
            self.foot_polygon(
                self.right_geom_ids,
                level_rotation,
            )
        )

        left_valid = (
            len(left_hull) >= 3
            and math.isfinite(left_area)
            and left_area
            >= self.minimum_foot_polygon_area_m2
        )

        right_valid = (
            len(right_hull) >= 3
            and math.isfinite(right_area)
            and right_area
            >= self.minimum_foot_polygon_area_m2
        )

        support_mode = int(
            contact_state.support_mode
        )

        active_points: List[Point2] = []
        required_polygons_valid = False

        if support_mode == int(
            ContactState.SUPPORT_LEFT
        ):
            active_points = list(
                left_hull
            )

            required_polygons_valid = (
                left_valid
            )

        elif support_mode == int(
            ContactState.SUPPORT_RIGHT
        ):
            active_points = list(
                right_hull
            )

            required_polygons_valid = (
                right_valid
            )

        elif support_mode == int(
            ContactState.SUPPORT_DOUBLE
        ):
            active_points = (
                list(left_hull)
                + list(right_hull)
            )

            required_polygons_valid = (
                left_valid
                and right_valid
            )

        support_hull = (
            convex_hull(active_points)
            if required_polygons_valid
            else []
        )

        (
            support_area,
            centroid,
        ) = polygon_area_and_centroid(
            support_hull
        )

        polygon_valid = (
            required_polygons_valid
            and len(support_hull) >= 3
            and math.isfinite(support_area)
            and support_area
            >= self.minimum_support_polygon_area_m2
            and finite_sequence(centroid)
        )

        if polygon_valid:
            x_values = [
                point[0]
                for point in support_hull
            ]

            y_values = [
                point[1]
                for point in support_hull
            ]

            status_message = (
                'Kinematic support polygon valid: '
                f'mode={support_mode}, '
                f'vertices={len(support_hull)}, '
                f'area={support_area:.6f} m^2'
            )

        else:
            x_values = []
            y_values = []

            status_message = (
                'Support polygon invalid: '
                f'left_valid={left_valid}, '
                f'right_valid={right_valid}, '
                f'left_area={left_area:.6f}, '
                f'right_area={right_area:.6f}, '
                f'support_area={support_area:.6f}'
            )

        output = SupportPolygonState()

        output.header.stamp = (
            self.get_clock().now().to_msg()
        )

        output.header.frame_id = (
            self.output_frame_id
        )

        self.sequence += 1
        output.sequence = self.sequence

        copy_stamp(
            output.source_stamp,
            contact_state.source_stamp,
        )

        output.source_age_sec = float(
            source_age_sec
        )

        output.input_skew_sec = float(
            input_skew_sec
        )

        output.support_mode = support_mode

        output.left_contact = bool(
            contact_state.left_contact
        )

        output.right_contact = bool(
            contact_state.right_contact
        )

        output.left_foot_polygon = (
            make_polygon(left_hull)
        )

        output.right_foot_polygon = (
            make_polygon(right_hull)
        )

        output.support_polygon = (
            make_polygon(support_hull)
        )

        output.centroid = Point()

        output.centroid.x = (
            float(centroid[0])
            if polygon_valid
            else math.nan
        )

        output.centroid.y = (
            float(centroid[1])
            if polygon_valid
            else math.nan
        )

        output.centroid.z = 0.0

        output.area_m2 = (
            float(support_area)
            if polygon_valid
            else math.nan
        )

        output.minimum_x = (
            min(x_values)
            if polygon_valid
            else math.nan
        )

        output.maximum_x = (
            max(x_values)
            if polygon_valid
            else math.nan
        )

        output.minimum_y = (
            min(y_values)
            if polygon_valid
            else math.nan
        )

        output.maximum_y = (
            max(y_values)
            if polygon_valid
            else math.nan
        )

        output.left_vertex_count = len(
            left_hull
        )

        output.right_vertex_count = len(
            right_hull
        )

        output.support_vertex_count = len(
            support_hull
        )

        output.left_foot_geom_count = len(
            self.left_geom_ids
        )

        output.right_foot_geom_count = len(
            self.right_geom_ids
        )

        output.model_source = str(
            self.model_path
        )

        output.left_support_root_body = (
            self.left_support_root_body_name
        )

        output.right_support_root_body = (
            self.right_support_root_body_name
        )

        output.robot_model_valid = (
            self.model_valid
        )

        output.synchronized_inputs = True

        output.left_polygon_valid = (
            left_valid
        )

        output.right_polygon_valid = (
            right_valid
        )

        output.polygon_valid = (
            polygon_valid
        )

        output.estimate_valid = (
            polygon_valid
        )

        output.status_message = (
            status_message
        )

        self.output_publisher.publish(
            output
        )

        self.update_last_state(
            output,
            left_area,
            right_area,
            support_area,
        )

    def update_last_state(
        self,
        output: SupportPolygonState,
        left_area: float,
        right_area: float,
        support_area: float,
    ) -> None:
        """Store concise diagnostic state."""

        self.last_source_age_sec = float(
            output.source_age_sec
        )

        self.last_input_skew_sec = float(
            output.input_skew_sec
        )

        self.last_left_area_m2 = float(
            left_area
        )

        self.last_right_area_m2 = float(
            right_area
        )

        self.last_support_area_m2 = float(
            support_area
        )

        self.last_support_mode = int(
            output.support_mode
        )

        self.last_synchronized_inputs = bool(
            output.synchronized_inputs
        )

        self.last_polygon_valid = bool(
            output.polygon_valid
        )

        self.last_estimate_valid = bool(
            output.estimate_valid
        )

        self.last_status_message = str(
            output.status_message
        )

    def reset_callback(
        self,
        request: Trigger.Request,
        response: Trigger.Response,
    ) -> Trigger.Response:
        """
        Clear cached runtime input.

        The already audited MJCF model is preserved, so reset does not cause
        model parsing or filesystem access in the operating control path.
        """

        del request

        self.latest_humanoid_state = None

        self.last_source_age_sec = math.nan
        self.last_input_skew_sec = math.nan

        self.last_left_area_m2 = math.nan
        self.last_right_area_m2 = math.nan
        self.last_support_area_m2 = math.nan

        self.last_support_mode = (
            ContactState.SUPPORT_UNKNOWN
        )

        self.last_synchronized_inputs = False
        self.last_polygon_valid = False
        self.last_estimate_valid = False

        self.last_status_message = (
            self.initial_status_message()
        )

        response.success = (
            self.configuration_valid
            and self.model_valid
        )

        if response.success:
            response.message = (
                'Support-polygon estimator reset; '
                'waiting for fresh inputs'
            )
        else:
            response.message = (
                self.initial_status_message()
            )

        return response

    def diagnostic_value(
        self,
        name: str,
        value,
    ) -> KeyValue:
        """Build one diagnostic key/value entry."""

        item = KeyValue()
        item.key = name
        item.value = str(value)

        return item

    def publish_diagnostics(self) -> None:
        """Publish estimator health at the configured rate."""

        diagnostic_array = DiagnosticArray()

        diagnostic_array.header.stamp = (
            self.get_clock().now().to_msg()
        )

        status = DiagnosticStatus()

        status.name = (
            'humanoid_control/'
            'support_polygon_estimator'
        )

        status.hardware_id = 'ASIMOV_v1'

        if (
            not self.configuration_valid
            or not self.model_valid
        ):
            status.level = (
                DiagnosticStatus.ERROR
            )

        elif self.last_estimate_valid:
            status.level = (
                DiagnosticStatus.OK
            )

        else:
            status.level = (
                DiagnosticStatus.WARN
            )

        status.message = (
            self.last_status_message
        )

        status.values = [
            self.diagnostic_value(
                'model_valid',
                self.model_valid,
            ),
            self.diagnostic_value(
                'model_source',
                self.model_path,
            ),
            self.diagnostic_value(
                'left_support_root',
                self.left_support_root_body_name,
            ),
            self.diagnostic_value(
                'right_support_root',
                self.right_support_root_body_name,
            ),
            self.diagnostic_value(
                'left_geom_count',
                len(self.left_geom_ids),
            ),
            self.diagnostic_value(
                'right_geom_count',
                len(self.right_geom_ids),
            ),
            self.diagnostic_value(
                'source_age_sec',
                self.last_source_age_sec,
            ),
            self.diagnostic_value(
                'input_skew_sec',
                self.last_input_skew_sec,
            ),
            self.diagnostic_value(
                'support_mode',
                self.last_support_mode,
            ),
            self.diagnostic_value(
                'left_area_m2',
                self.last_left_area_m2,
            ),
            self.diagnostic_value(
                'right_area_m2',
                self.last_right_area_m2,
            ),
            self.diagnostic_value(
                'support_area_m2',
                self.last_support_area_m2,
            ),
            self.diagnostic_value(
                'synchronized_inputs',
                self.last_synchronized_inputs,
            ),
            self.diagnostic_value(
                'polygon_valid',
                self.last_polygon_valid,
            ),
            self.diagnostic_value(
                'estimate_valid',
                self.last_estimate_valid,
            ),
        ]

        diagnostic_array.status.append(
            status
        )

        self.diagnostic_publisher.publish(
            diagnostic_array
        )


def main(args=None) -> None:
    """
    Run the support-polygon estimator with guarded ROS shutdown handling.

    The exact rclpy subscription take-message conversion RuntimeError is
    ignored only after the ROS context has entered shutdown. During normal
    operation, the same exception is re-raised.
    """

    rclpy.init(args=args)

    node = SupportPolygonEstimator()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        # Normal terminal or ros2 launch SIGINT shutdown.
        pass

    except ExternalShutdownException:
        # The executor observed that the ROS context was shut down.
        pass

    except RuntimeError as exception:
        shutdown_take_message_error = bool(
            not rclpy.ok()
            and (
                "Unable to convert call argument to Python object"
                in str(exception)
            )
        )

        if not shutdown_take_message_error:
            raise

    finally:
        try:
            node.destroy_node()

        except KeyboardInterrupt:
            # A second SIGINT may arrive while ROS entities are destroyed.
            pass

        except RuntimeError:
            # Suppress cleanup handle errors only after shutdown begins.
            if rclpy.ok():
                raise

        finally:
            if rclpy.ok():
                rclpy.shutdown()


if __name__ == '__main__':
    main()
