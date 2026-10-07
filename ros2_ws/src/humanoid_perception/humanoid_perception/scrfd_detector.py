#!/usr/bin/env python3
"""SCRFD face detector core (ROS-independent).

Runs the SCRFD ONNX model (InsightFace ``det_10g``) directly through ONNX
Runtime. Only NumPy, OpenCV and ONNX Runtime are used; there is no ROS and no
InsightFace dependency, so this module can be unit-tested and reused from
standalone tools.

Scope (Bundle 2): observed face geometry and confidence only. No identity,
embedding, database, tracking or robot-action logic belongs in this module.

Coordinate conventions
----------------------
* Pixel coordinates are continuous, in the ORIGINAL source image, origin at
  the top-left corner, x to the right, y down. Boxes are ``[x1, y1, x2, y2]``
  and are clipped to ``[0, width] x [0, height]``.
* Landmarks are ``[5, 2]`` (x, y) in the order of ``LANDMARK_NAMES``. "Left"
  and "right" are as seen in the image (image-left eye = subject's right eye),
  which is the convention of the InsightFace/ArcFace alignment template.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import time
from typing import Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np


FEATURE_STRIDES: Tuple[int, ...] = (8, 16, 32)
NUM_ANCHORS = 2
NUM_LANDMARKS = 5
LANDMARK_NAMES: Tuple[str, ...] = (
    'left_eye',
    'right_eye',
    'nose',
    'left_mouth_corner',
    'right_mouth_corner',
)

INPUT_MEAN = 127.5
INPUT_STD = 128.0

DEFAULT_INPUT_WIDTH = 640
DEFAULT_INPUT_HEIGHT = 640
DEFAULT_CONFIDENCE_THRESHOLD = 0.50
DEFAULT_NMS_THRESHOLD = 0.40
# Conservative: only rejects tiny boxes (shorter side < 8 source pixels) that
# are far below what downstream alignment/recognition can use.
DEFAULT_MINIMUM_FACE_SIZE = 8.0
DEFAULT_EXECUTION_PROVIDER = 'CPUExecutionProvider'

# Scores from this model are already sigmoid probabilities. Anything outside
# [0, 1] (beyond float noise) means the wrong model or a corrupted output.
_SCORE_RANGE_TOLERANCE = 1e-3


class SCRFDError(RuntimeError):
    """Base class for SCRFD detector errors."""


class InvalidImageError(SCRFDError, ValueError):
    """Input image is missing, empty or not an HxWx3 uint8 BGR array."""


class ModelLoadError(SCRFDError):
    """The ONNX model or execution provider could not be loaded/validated."""


class ModelOutputError(SCRFDError):
    """Model outputs are incompatible with the SCRFD decode contract."""


@dataclass(frozen=True)
class FaceDetection:
    """One detected face in source-image pixel coordinates."""

    bbox: np.ndarray          # float32 [4]: x1, y1, x2, y2
    confidence: float
    landmarks: np.ndarray     # float32 [5, 2]: LANDMARK_NAMES order

    @property
    def width(self) -> float:
        return float(self.bbox[2] - self.bbox[0])

    @property
    def height(self) -> float:
        return float(self.bbox[3] - self.bbox[1])

    def normalized_bbox(self, image_width: int, image_height: int) -> np.ndarray:
        return normalize_bbox(self.bbox, image_width, image_height)

    def normalized_landmarks(self, image_width: int, image_height: int) -> np.ndarray:
        return normalize_points(self.landmarks, image_width, image_height)


@dataclass(frozen=True)
class LetterboxInfo:
    """Geometry of the aspect-ratio-preserving resize + bottom/right padding."""

    source_width: int
    source_height: int
    resized_width: int
    resized_height: int
    input_width: int
    input_height: int
    scale_x: float            # resized_width / source_width
    scale_y: float            # resized_height / source_height


@dataclass(frozen=True)
class DetectionTiming:
    """Per-stage latency of one ``SCRFDDetector.detect`` call, milliseconds."""

    preprocess_ms: float
    inference_ms: float
    postprocess_ms: float

    @property
    def total_ms(self) -> float:
        return self.preprocess_ms + self.inference_ms + self.postprocess_ms


@dataclass(frozen=True)
class DetectionResult:
    """Detections for one image, sorted by descending confidence."""

    detections: List[FaceDetection]
    image_width: int
    image_height: int
    letterbox: LetterboxInfo
    timing: DetectionTiming


# ---------------------------------------------------------------------------
# Preprocessing
# ---------------------------------------------------------------------------

def validate_image(image) -> None:
    """Raise ``InvalidImageError`` unless ``image`` is a non-empty HxWx3 uint8 array."""
    if image is None:
        raise InvalidImageError('image is None')
    if not isinstance(image, np.ndarray):
        raise InvalidImageError(f'image must be numpy.ndarray, got {type(image).__name__}')
    if image.dtype != np.uint8:
        raise InvalidImageError(f'image dtype must be uint8, got {image.dtype}')
    if image.ndim != 3 or image.shape[2] != 3:
        raise InvalidImageError(f'image must be HxWx3 BGR, got shape {image.shape}')
    if image.shape[0] < 1 or image.shape[1] < 1:
        raise InvalidImageError(f'image is empty, shape {image.shape}')


def compute_letterbox(
    source_width: int,
    source_height: int,
    input_width: int,
    input_height: int,
) -> LetterboxInfo:
    """Fit the source image inside the network input without changing aspect ratio."""
    if source_width < 1 or source_height < 1:
        raise InvalidImageError(f'invalid source size {source_width}x{source_height}')
    scale = min(input_width / source_width, input_height / source_height)
    resized_width = min(input_width, max(1, int(round(source_width * scale))))
    resized_height = min(input_height, max(1, int(round(source_height * scale))))
    return LetterboxInfo(
        source_width=int(source_width),
        source_height=int(source_height),
        resized_width=resized_width,
        resized_height=resized_height,
        input_width=int(input_width),
        input_height=int(input_height),
        scale_x=resized_width / source_width,
        scale_y=resized_height / source_height,
    )


def preprocess(
    image: np.ndarray,
    input_width: int = DEFAULT_INPUT_WIDTH,
    input_height: int = DEFAULT_INPUT_HEIGHT,
) -> Tuple[np.ndarray, LetterboxInfo]:
    """Letterbox a BGR image and return the NCHW float32 RGB tensor plus geometry.

    The resized image is placed at the top-left of a zero canvas, so network
    coordinates map back to source coordinates by dividing by the scale only.
    """
    validate_image(image)
    height, width = image.shape[:2]
    info = compute_letterbox(width, height, input_width, input_height)

    if (info.resized_width, info.resized_height) == (width, height):
        resized = image
    else:
        resized = cv2.resize(
            image, (info.resized_width, info.resized_height), interpolation=cv2.INTER_LINEAR)

    canvas = np.zeros((input_height, input_width, 3), dtype=np.uint8)
    canvas[:info.resized_height, :info.resized_width] = resized

    blob = cv2.dnn.blobFromImage(
        canvas,
        scalefactor=1.0 / INPUT_STD,
        size=(input_width, input_height),
        mean=(INPUT_MEAN, INPUT_MEAN, INPUT_MEAN),
        swapRB=True,
    )
    return np.ascontiguousarray(blob, dtype=np.float32), info


# ---------------------------------------------------------------------------
# Decode helpers
# ---------------------------------------------------------------------------

def anchor_count(input_width: int, input_height: int, stride: int,
                 num_anchors: int = NUM_ANCHORS) -> int:
    return (input_height // stride) * (input_width // stride) * num_anchors


def anchor_centers(feature_height: int, feature_width: int, stride: int,
                   num_anchors: int = NUM_ANCHORS) -> np.ndarray:
    """Return ``[H*W*A, 2]`` (x, y) network-space anchor centers, row-major.

    Each grid location is repeated ``num_anchors`` times consecutively, which
    matches the SCRFD output layout.
    """
    ys, xs = np.mgrid[:feature_height, :feature_width]
    centers = np.stack([xs, ys], axis=-1).reshape(-1, 2).astype(np.float32) * stride
    if num_anchors > 1:
        centers = np.repeat(centers, num_anchors, axis=0)
    return centers


def distance2bbox(points: np.ndarray, distance: np.ndarray) -> np.ndarray:
    """Convert (left, top, right, bottom) distances to ``[x1, y1, x2, y2]``."""
    return np.stack([
        points[:, 0] - distance[:, 0],
        points[:, 1] - distance[:, 1],
        points[:, 0] + distance[:, 2],
        points[:, 1] + distance[:, 3],
    ], axis=-1)


def distance2kps(points: np.ndarray, distance: np.ndarray) -> np.ndarray:
    """Convert ``[N, 2K]`` (dx, dy) offsets to ``[N, K, 2]`` absolute points."""
    num_points = distance.shape[1] // 2
    offsets = distance.reshape(-1, num_points, 2)
    return points[:, None, :] + offsets


def nms(boxes: np.ndarray, scores: np.ndarray, iou_threshold: float) -> np.ndarray:
    """Greedy IoU non-maximum suppression; returns kept indices, best first.

    Deterministic: ties in score are broken by original index (stable sort).
    """
    if boxes.shape[0] == 0:
        return np.zeros((0,), dtype=np.int64)
    x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    areas = np.maximum(x2 - x1, 0.0) * np.maximum(y2 - y1, 0.0)
    order = np.argsort(-scores, kind='stable')
    keep = []
    while order.size > 0:
        i = order[0]
        keep.append(i)
        rest = order[1:]
        inter_w = np.maximum(0.0, np.minimum(x2[i], x2[rest]) - np.maximum(x1[i], x1[rest]))
        inter_h = np.maximum(0.0, np.minimum(y2[i], y2[rest]) - np.maximum(y1[i], y1[rest]))
        inter = inter_w * inter_h
        union = areas[i] + areas[rest] - inter
        iou = np.divide(inter, union, out=np.zeros_like(inter), where=union > 0.0)
        order = rest[iou <= iou_threshold]
    return np.asarray(keep, dtype=np.int64)


def restore_to_source(boxes: np.ndarray, landmarks: np.ndarray,
                      info: LetterboxInfo) -> Tuple[np.ndarray, np.ndarray]:
    """Map network-space boxes ``[N, 4]`` and landmarks ``[N, K, 2]`` to source pixels."""
    boxes = boxes / np.array(
        [info.scale_x, info.scale_y, info.scale_x, info.scale_y], dtype=np.float32)
    landmarks = landmarks / np.array([info.scale_x, info.scale_y], dtype=np.float32)
    return boxes.astype(np.float32), landmarks.astype(np.float32)


def clip_boxes(boxes: np.ndarray, image_width: int, image_height: int) -> np.ndarray:
    out = boxes.copy()
    out[..., 0::2] = np.clip(out[..., 0::2], 0.0, float(image_width))
    out[..., 1::2] = np.clip(out[..., 1::2], 0.0, float(image_height))
    return out


def clip_points(points: np.ndarray, image_width: int, image_height: int) -> np.ndarray:
    out = points.copy()
    out[..., 0] = np.clip(out[..., 0], 0.0, float(image_width))
    out[..., 1] = np.clip(out[..., 1], 0.0, float(image_height))
    return out


def normalize_bbox(bbox: np.ndarray, image_width: int, image_height: int) -> np.ndarray:
    """Return ``[x1, y1, x2, y2]`` divided by image size and clipped to [0, 1]."""
    if image_width < 1 or image_height < 1:
        raise ValueError(f'invalid image size {image_width}x{image_height}')
    scale = np.array([image_width, image_height, image_width, image_height], dtype=np.float32)
    return np.clip(np.asarray(bbox, dtype=np.float32) / scale, 0.0, 1.0)


def normalize_points(points: np.ndarray, image_width: int, image_height: int) -> np.ndarray:
    if image_width < 1 or image_height < 1:
        raise ValueError(f'invalid image size {image_width}x{image_height}')
    scale = np.array([image_width, image_height], dtype=np.float32)
    return np.clip(np.asarray(points, dtype=np.float32) / scale, 0.0, 1.0)


def _as_level_array(array, expected_rows: int, columns: int, name: str) -> np.ndarray:
    array = np.asarray(array)
    if array.ndim == 3 and array.shape[0] == 1:
        array = array[0]
    if array.shape != (expected_rows, columns):
        raise ModelOutputError(
            f'{name}: expected shape ({expected_rows}, {columns}), got {array.shape}')
    if not np.issubdtype(array.dtype, np.floating):
        raise ModelOutputError(f'{name}: expected floating dtype, got {array.dtype}')
    return array


def split_outputs(
    outputs: Sequence[np.ndarray],
    input_width: int,
    input_height: int,
) -> List[Tuple[int, np.ndarray, np.ndarray, np.ndarray]]:
    """Validate and group raw outputs into ``(stride, scores, bbox, kps)`` per level.

    Expected order (det_10g): scores x3, bbox x3, landmarks x3, each in
    stride order 8, 16, 32. Raises ``ModelOutputError`` on any mismatch.
    """
    num_levels = len(FEATURE_STRIDES)
    if len(outputs) != 3 * num_levels:
        raise ModelOutputError(
            f'expected {3 * num_levels} model outputs, got {len(outputs)}')

    levels = []
    for level, stride in enumerate(FEATURE_STRIDES):
        if input_width % stride or input_height % stride:
            raise ModelOutputError(
                f'input {input_width}x{input_height} is not divisible by stride {stride}')
        rows = anchor_count(input_width, input_height, stride)
        scores = _as_level_array(outputs[level], rows, 1, f'stride {stride} scores')
        bbox = _as_level_array(outputs[level + num_levels], rows, 4, f'stride {stride} bbox')
        kps = _as_level_array(
            outputs[level + 2 * num_levels], rows, 2 * NUM_LANDMARKS,
            f'stride {stride} landmarks')
        finite_scores = scores[np.isfinite(scores)]
        if finite_scores.size and (
                finite_scores.min() < -_SCORE_RANGE_TOLERANCE
                or finite_scores.max() > 1.0 + _SCORE_RANGE_TOLERANCE):
            raise ModelOutputError(
                f'stride {stride} scores outside [0, 1] '
                f'(min={finite_scores.min():.4f}, max={finite_scores.max():.4f}); '
                'model is not a sigmoid-output SCRFD detector')
        levels.append((stride, scores[:, 0], bbox, kps))
    return levels


_ANCHOR_CACHE: Dict[Tuple[int, int, int], np.ndarray] = {}


def _cached_anchor_centers(feature_height: int, feature_width: int, stride: int) -> np.ndarray:
    key = (feature_height, feature_width, stride)
    centers = _ANCHOR_CACHE.get(key)
    if centers is None:
        centers = anchor_centers(feature_height, feature_width, stride)
        centers.setflags(write=False)
        _ANCHOR_CACHE[key] = centers
    return centers


def decode_outputs(
    outputs: Sequence[np.ndarray],
    info: LetterboxInfo,
    confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
    nms_threshold: float = DEFAULT_NMS_THRESHOLD,
    minimum_face_size: float = DEFAULT_MINIMUM_FACE_SIZE,
) -> List[FaceDetection]:
    """Decode raw SCRFD outputs into source-image ``FaceDetection`` objects.

    Order: validate shapes -> confidence filter -> distance decode (network
    space) -> reject non-finite -> restore to source -> NMS -> clip -> reject
    degenerate / too-small boxes -> sort by descending confidence.
    """
    levels = split_outputs(outputs, info.input_width, info.input_height)

    level_scores, level_boxes, level_kps = [], [], []
    for stride, scores, bbox_dist, kps_dist in levels:
        mask = scores >= confidence_threshold        # NaN compares False
        if not np.any(mask):
            continue
        centers = _cached_anchor_centers(
            info.input_height // stride, info.input_width // stride, stride)[mask]
        level_scores.append(scores[mask].astype(np.float32))
        level_boxes.append(distance2bbox(centers, bbox_dist[mask] * stride))
        level_kps.append(distance2kps(centers, kps_dist[mask] * stride))

    if not level_scores:
        return []

    scores = np.concatenate(level_scores)
    boxes = np.concatenate(level_boxes).astype(np.float32)
    kps = np.concatenate(level_kps).astype(np.float32)

    finite = (np.isfinite(scores)
              & np.isfinite(boxes).all(axis=1)
              & np.isfinite(kps).all(axis=(1, 2)))
    scores, boxes, kps = scores[finite], boxes[finite], kps[finite]
    if scores.size == 0:
        return []

    boxes, kps = restore_to_source(boxes, kps, info)
    keep = nms(boxes, scores, nms_threshold)

    width, height = info.source_width, info.source_height
    detections = []
    for index in keep:
        bbox = clip_boxes(boxes[index], width, height)
        box_w = bbox[2] - bbox[0]
        box_h = bbox[3] - bbox[1]
        if not (box_w > 0.0 and box_h > 0.0):
            continue
        if min(box_w, box_h) < minimum_face_size:
            continue
        landmarks = clip_points(kps[index], width, height)
        if landmarks.shape != (NUM_LANDMARKS, 2):
            continue
        detections.append(FaceDetection(
            bbox=bbox.astype(np.float32),
            confidence=float(scores[index]),
            landmarks=landmarks.astype(np.float32),
        ))

    detections.sort(key=lambda d: -d.confidence)
    return detections


# ---------------------------------------------------------------------------
# Detector
# ---------------------------------------------------------------------------

def _validate_settings(input_width: int, input_height: int, confidence_threshold: float,
                       nms_threshold: float, minimum_face_size: float) -> None:
    for name, value in (('input_width', input_width), ('input_height', input_height)):
        if int(value) <= 0 or int(value) % max(FEATURE_STRIDES):
            raise ValueError(
                f'{name}={value} must be a positive multiple of {max(FEATURE_STRIDES)}')
    if not 0.0 <= confidence_threshold <= 1.0:
        raise ValueError(f'confidence_threshold={confidence_threshold} must be in [0, 1]')
    if not 0.0 < nms_threshold <= 1.0:
        raise ValueError(f'nms_threshold={nms_threshold} must be in (0, 1]')
    if minimum_face_size < 0.0:
        raise ValueError(f'minimum_face_size={minimum_face_size} must be >= 0')


class SCRFDDetector:
    """SCRFD face detector on ONNX Runtime.

    ``session`` may be any object with the ``onnxruntime.InferenceSession``
    interface (``get_inputs``, ``get_outputs``, ``get_providers``, ``run``);
    it exists so the full ``detect`` path can be tested without the model file.
    """

    def __init__(
        self,
        model_path: str,
        input_width: int = DEFAULT_INPUT_WIDTH,
        input_height: int = DEFAULT_INPUT_HEIGHT,
        confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
        nms_threshold: float = DEFAULT_NMS_THRESHOLD,
        minimum_face_size: float = DEFAULT_MINIMUM_FACE_SIZE,
        execution_provider: str = DEFAULT_EXECUTION_PROVIDER,
        intra_op_num_threads: int = 0,
        session=None,
    ) -> None:
        _validate_settings(input_width, input_height, confidence_threshold,
                           nms_threshold, minimum_face_size)
        self.model_path = str(Path(model_path).expanduser())
        self.input_width = int(input_width)
        self.input_height = int(input_height)
        self.confidence_threshold = float(confidence_threshold)
        self.nms_threshold = float(nms_threshold)
        self.minimum_face_size = float(minimum_face_size)
        self.requested_provider = execution_provider

        self._session = session if session is not None else self._create_session(
            self.model_path, execution_provider, int(intra_op_num_threads))
        self.execution_provider = self._session.get_providers()[0]
        if self.execution_provider != execution_provider:
            raise ModelLoadError(
                f'requested {execution_provider} but session is using '
                f'{self.execution_provider}')
        self.input_name, self.output_names = self._validate_model_io(self._session)

    @staticmethod
    def _create_session(model_path: str, provider: str, intra_op_num_threads: int):
        try:
            import onnxruntime as ort
        except ImportError as exc:
            raise ModelLoadError(f'onnxruntime is not importable: {exc}') from exc

        if not Path(model_path).is_file():
            raise ModelLoadError(f'model file not found: {model_path}')
        available = ort.get_available_providers()
        if provider not in available:
            raise ModelLoadError(
                f'execution provider {provider} not available (available: {available})')

        options = ort.SessionOptions()
        # Dynamic-shape outputs trigger benign VerifyOutputSizes warnings for
        # non-640 inputs; keep only errors in the log.
        options.log_severity_level = 3
        if intra_op_num_threads > 0:
            options.intra_op_num_threads = intra_op_num_threads
            options.inter_op_num_threads = 1
        try:
            return ort.InferenceSession(model_path, sess_options=options, providers=[provider])
        except Exception as exc:
            raise ModelLoadError(f'failed to load {model_path}: {exc}') from exc

    @staticmethod
    def _validate_model_io(session) -> Tuple[str, List[str]]:
        inputs = session.get_inputs()
        if len(inputs) != 1:
            raise ModelLoadError(f'expected 1 model input, got {len(inputs)}')
        shape = list(inputs[0].shape)
        if len(shape) != 4 or shape[1] != 3:
            raise ModelLoadError(f'expected NCHW 3-channel input, got shape {shape}')

        outputs = session.get_outputs()
        num_levels = len(FEATURE_STRIDES)
        if len(outputs) != 3 * num_levels:
            raise ModelLoadError(
                f'expected {3 * num_levels} outputs (scores/bbox/kps x strides '
                f'{FEATURE_STRIDES}), got {len(outputs)}')
        expected_last = [1] * num_levels + [4] * num_levels + [2 * NUM_LANDMARKS] * num_levels
        for output, last in zip(outputs, expected_last):
            if output.shape and isinstance(output.shape[-1], int) and output.shape[-1] != last:
                raise ModelLoadError(
                    f'output {output.name} last dim {output.shape[-1]}, expected {last}; '
                    'model has no 5-point landmark head or unexpected output order')
        return inputs[0].name, [o.name for o in outputs]

    def run_model(self, blob: np.ndarray) -> List[np.ndarray]:
        expected = (1, 3, self.input_height, self.input_width)
        if blob.shape != expected or blob.dtype != np.float32:
            raise InvalidImageError(
                f'input tensor must be float32 {expected}, got {blob.dtype} {blob.shape}')
        return self._session.run(self.output_names, {self.input_name: blob})

    def detect(self, image: np.ndarray) -> DetectionResult:
        """Detect faces in a BGR uint8 image.

        Raises ``InvalidImageError`` for bad input and ``ModelOutputError`` for
        incompatible model outputs; never returns partially-decoded results.
        """
        t0 = time.perf_counter()
        blob, info = preprocess(image, self.input_width, self.input_height)
        t1 = time.perf_counter()
        outputs = self.run_model(blob)
        t2 = time.perf_counter()
        detections = decode_outputs(
            outputs, info, self.confidence_threshold, self.nms_threshold,
            self.minimum_face_size)
        t3 = time.perf_counter()
        return DetectionResult(
            detections=detections,
            image_width=info.source_width,
            image_height=info.source_height,
            letterbox=info,
            timing=DetectionTiming(
                preprocess_ms=(t1 - t0) * 1000.0,
                inference_ms=(t2 - t1) * 1000.0,
                postprocess_ms=(t3 - t2) * 1000.0,
            ),
        )

    def describe(self) -> Dict[str, object]:
        return {
            'model_path': self.model_path,
            'execution_provider': self.execution_provider,
            'input_size': f'{self.input_width}x{self.input_height}',
            'confidence_threshold': self.confidence_threshold,
            'nms_threshold': self.nms_threshold,
            'minimum_face_size': self.minimum_face_size,
        }


def load_detector_from_dict(config: Dict[str, object],
                            model_path: Optional[str] = None) -> SCRFDDetector:
    """Build a detector from a flat dict of the same keys as the ROS parameters."""
    return SCRFDDetector(
        model_path=str(model_path or config['model_path']),
        input_width=int(config.get('input_width', DEFAULT_INPUT_WIDTH)),
        input_height=int(config.get('input_height', DEFAULT_INPUT_HEIGHT)),
        confidence_threshold=float(
            config.get('confidence_threshold', DEFAULT_CONFIDENCE_THRESHOLD)),
        nms_threshold=float(config.get('nms_threshold', DEFAULT_NMS_THRESHOLD)),
        minimum_face_size=float(config.get('minimum_face_size', DEFAULT_MINIMUM_FACE_SIZE)),
        execution_provider=str(config.get('execution_provider', DEFAULT_EXECUTION_PROVIDER)),
        intra_op_num_threads=int(config.get('intra_op_num_threads', 0)),
    )
