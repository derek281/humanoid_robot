"""Detect floor and table-height planes in a level, ground-referenced frame."""

import json
import math
import time

import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import PointCloud2
from sensor_msgs_py.point_cloud2 import dtype_from_fields
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException, TransformListener


PLANE_DISTANCE_M = 0.025
MIN_UP_COMPONENT = math.cos(math.radians(15))
MIN_INLIERS = 45
MAX_POINTS_PER_BAND = 4000


def cloud_xyz(cloud):
    dtype = dtype_from_fields(cloud.fields, point_step=cloud.point_step)
    if not {"x", "y", "z"}.issubset(dtype.names or ()):
        raise ValueError("Point cloud is missing XYZ fields")
    if cloud.row_step < cloud.width * cloud.point_step:
        raise ValueError("Point cloud has an invalid row stride")
    dtype = dtype.newbyteorder(">" if cloud.is_bigendian else "<")
    points = np.ndarray(
        (cloud.height, cloud.width), dtype=dtype, buffer=cloud.data,
        strides=(cloud.row_step, cloud.point_step),
    )
    xyz = np.column_stack([points[axis].ravel() for axis in ("x", "y", "z")])
    return xyz[np.isfinite(xyz).all(axis=1) & np.any(xyz != 0, axis=1)]


def transform_points(points, transform):
    rotation = transform.rotation
    vector = np.array([rotation.x, rotation.y, rotation.z])
    norm = np.linalg.norm(np.r_[vector, rotation.w])
    translation = transform.translation
    offset = np.array([translation.x, translation.y, translation.z])
    if not np.isfinite(norm) or norm == 0 or not np.isfinite(offset).all():
        raise ValueError("Invalid point cloud transform")
    vector = vector / norm
    doubled_cross = 2 * np.cross(vector, points)
    return points + rotation.w / norm * doubled_cross + np.cross(vector, doubled_cross) + offset


def fit_horizontal_plane(points, height_range, minimum_span, rng):
    points = points[(points[:, 2] >= height_range[0]) & (points[:, 2] <= height_range[1])]
    if len(points) < MIN_INLIERS:
        return None
    if len(points) > MAX_POINTS_PER_BAND:
        points = points[rng.choice(len(points), MAX_POINTS_PER_BAND, replace=False)]

    best = None
    best_count = MIN_INLIERS - 1
    for _ in range(64):
        first, second, third = points[rng.choice(len(points), 3, replace=False)]
        normal = np.cross(second - first, third - first)
        length = np.linalg.norm(normal)
        if length < 1e-8 or abs(normal[2]) < MIN_UP_COMPONENT * length:
            continue
        normal /= length
        inliers = np.abs(np.einsum("ij,j->i", points, normal) - first @ normal) <= PLANE_DISTANCE_M
        count = np.count_nonzero(inliers)
        if count > best_count:
            best, best_count = inliers, count
    if best is None:
        return None

    support = points[best]
    center = support.mean(axis=0)
    centered = support - center
    _, vectors = np.linalg.eigh(centered.T @ centered)
    normal = vectors[:, 0]
    if normal[2] < 0:
        normal = -normal
    if normal[2] < MIN_UP_COMPONENT:
        return None
    # Measure both in-plane axes so thin strips and collinear points cannot qualify.
    projected = centered @ vectors[:, 1:]
    lower, upper = np.quantile(projected, (0.05, 0.95), axis=0)
    spans = sorted((upper - lower).tolist())
    if spans[0] < minimum_span:
        return None
    return {
        "center_m": center.tolist(),
        "normal": normal.tolist(),
        "offset_m": float(-normal @ center),
        "span_m": spans,
        "inliers": int(best_count),
        "sample_count": len(points),
        "rmse_m": float(np.sqrt(np.mean((centered @ normal) ** 2))),
    }


class TablePlaneDetectionNode(Node):
    def __init__(self):
        super().__init__("table_plane_detection_node")
        input_topic = self.declare_parameter("pointcloud_topic", "/camera/depth/points").value
        output_topic = self.declare_parameter("output_topic", "/perception/support_planes").value
        self.target_frame = self.declare_parameter("ground_frame", "base_footprint").value
        self.floor_tolerance = self.declare_parameter("floor_tolerance_m", 0.12).value
        self.table_min = self.declare_parameter("table_min_height_m", 0.45).value
        self.table_max = self.declare_parameter("table_max_height_m", 1.20).value
        self.max_rate = self.declare_parameter("max_rate_hz", 2.0).value
        if (
            not self.target_frame or not all(map(math.isfinite, (
                self.floor_tolerance, self.table_min, self.table_max, self.max_rate,
            )))
            or not 0 < self.floor_tolerance < self.table_min < self.table_max
            or self.max_rate <= 0
        ):
            raise ValueError("Expected a ground frame, ordered positive height bounds, and a positive max rate")
        self.last_frame = -math.inf
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.publisher = self.create_publisher(String, output_topic, 10)
        qos = QoSProfile(depth=1, reliability=qos_profile_sensor_data.reliability)
        self.create_subscription(PointCloud2, input_topic, self.on_cloud, qos)

    def on_cloud(self, cloud):
        now = time.monotonic()
        if now - self.last_frame < 1 / self.max_rate:
            return
        self.last_frame = now
        stamp = cloud.header.stamp
        result = {
            "stamp": {"sec": stamp.sec, "nanosec": stamp.nanosec},
            "frame_id": self.target_frame,
            "floor": None,
            "table": None,
        }
        try:
            if not cloud.header.frame_id or (stamp.sec == 0 and stamp.nanosec == 0):
                raise ValueError("Point cloud needs a frame and acquisition timestamp")
            points = cloud_xyz(cloud)
            if cloud.header.frame_id != self.target_frame:
                transform = self.tf_buffer.lookup_transform(
                    self.target_frame, cloud.header.frame_id, Time.from_msg(stamp),
                )
                points = transform_points(points, transform.transform)
            rng = np.random.default_rng(0)
            result["floor"] = fit_horizontal_plane(
                points, (-self.floor_tolerance, self.floor_tolerance), 0.30, rng,
            )
            result["table"] = fit_horizontal_plane(
                points, (self.table_min, self.table_max), 0.20, rng,
            )
        except (AssertionError, ValueError, TransformException) as error:
            result.update(floor=None, table=None, error=str(error))
        self.publisher.publish(String(data=json.dumps(result)))


def main(args=None):
    rclpy.init(args=args)
    node = TablePlaneDetectionNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
