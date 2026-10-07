"""Unit tests for the ROS-independent SCRFD detector core.

Run without ROS:
    python3 -m pytest src/humanoid_perception/test/test_scrfd_detector.py
"""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from humanoid_perception.scrfd_detector import (
    anchor_centers,
    anchor_count,
    clip_boxes,
    compute_letterbox,
    decode_outputs,
    distance2bbox,
    distance2kps,
    FEATURE_STRIDES,
    InvalidImageError,
    ModelLoadError,
    ModelOutputError,
    nms,
    normalize_bbox,
    NUM_ANCHORS,
    preprocess,
    SCRFDDetector,
    split_outputs,
    validate_image,
)


MODEL_PATH = Path(
    '/home/member1/robot_project/offline_packages/models/face_recognition/production/scrfd.onnx')
TEST_IMAGE_DIR = Path(__file__).resolve().parents[1] / 'offline_pkg' / '06_TEST_IMAGES'


# ---------------------------------------------------------------------------
# Synthetic SCRFD outputs
# ---------------------------------------------------------------------------

def empty_outputs(input_width=640, input_height=640):
    scores, boxes, kps = [], [], []
    for stride in FEATURE_STRIDES:
        rows = anchor_count(input_width, input_height, stride)
        scores.append(np.zeros((rows, 1), np.float32))
        boxes.append(np.zeros((rows, 4), np.float32))
        kps.append(np.zeros((rows, 10), np.float32))
    return scores + boxes + kps


def anchor_index(stride, gx, gy, anchor=0, input_width=640):
    return (gy * (input_width // stride) + gx) * NUM_ANCHORS + anchor


def put_face(outputs, stride, gx, gy, score, net_box, net_kps=None, anchor=0, input_width=640):
    """Write one candidate whose decoded network-space box is ``net_box``."""
    level = FEATURE_STRIDES.index(stride)
    idx = anchor_index(stride, gx, gy, anchor, input_width)
    cx, cy = gx * stride, gy * stride
    x1, y1, x2, y2 = net_box
    outputs[level][idx, 0] = score
    outputs[level + 3][idx] = np.array([cx - x1, cy - y1, x2 - cx, y2 - cy]) / stride
    if net_kps is None:
        net_kps = default_kps(net_box)
    offsets = (np.asarray(net_kps, np.float32) - np.array([cx, cy], np.float32)) / stride
    outputs[level + 6][idx] = offsets.reshape(-1)


def default_kps(box):
    x1, y1, x2, y2 = box
    w, h = x2 - x1, y2 - y1
    rel = np.array([[0.3, 0.4], [0.7, 0.4], [0.5, 0.6], [0.35, 0.8], [0.65, 0.8]])
    return rel * [w, h] + [x1, y1]


def info_640(source_width=640, source_height=640):
    return compute_letterbox(source_width, source_height, 640, 640)


class FakeSession:
    """Minimal stand-in for onnxruntime.InferenceSession."""

    def __init__(self, outputs_fn, provider='CPUExecutionProvider'):
        self._outputs_fn = outputs_fn
        self._provider = provider
        self.last_feed = None

    def get_inputs(self):
        return [SimpleNamespace(name='input.1', shape=[1, 3, '?', '?'])]

    def get_outputs(self):
        last = [1, 1, 1, 4, 4, 4, 10, 10, 10]
        return [SimpleNamespace(name=f'out{i}', shape=[None, d]) for i, d in enumerate(last)]

    def get_providers(self):
        return [self._provider]

    def run(self, names, feed):
        self.last_feed = feed
        return self._outputs_fn()


# ---------------------------------------------------------------------------
# 1-2. Distance decoding
# ---------------------------------------------------------------------------

def test_distance2bbox_decodes_ltrb_distances():
    points = np.array([[100.0, 50.0], [8.0, 16.0]], np.float32)
    dist = np.array([[10.0, 20.0, 30.0, 40.0], [0.0, 0.0, 8.0, 8.0]], np.float32)
    np.testing.assert_allclose(
        distance2bbox(points, dist), [[90, 30, 130, 90], [8, 16, 16, 24]])


def test_distance2kps_decodes_five_landmarks():
    points = np.array([[100.0, 50.0]], np.float32)
    dist = np.array([[-10, -5, 10, -5, 0, 5, -8, 15, 8, 15]], np.float32)
    kps = distance2kps(points, dist)
    assert kps.shape == (1, 5, 2)
    np.testing.assert_allclose(
        kps[0], [[90, 45], [110, 45], [100, 55], [92, 65], [108, 65]])


# ---------------------------------------------------------------------------
# 3-6. Anchors
# ---------------------------------------------------------------------------

def test_anchor_centers_are_xy_row_major_with_repeated_anchors():
    centers = anchor_centers(2, 3, 16, num_anchors=2)
    expected = [[0, 0], [0, 0], [16, 0], [16, 0], [32, 0], [32, 0],
                [0, 16], [0, 16], [16, 16], [16, 16], [32, 16], [32, 16]]
    np.testing.assert_array_equal(centers, expected)


@pytest.mark.parametrize('stride, expected', [(8, 12800), (16, 3200), (32, 800)])
def test_anchor_counts_for_640(stride, expected):
    assert anchor_count(640, 640, stride) == expected
    assert anchor_centers(640 // stride, 640 // stride, stride).shape == (expected, 2)


def test_each_stride_level_decodes_to_expected_box():
    for stride, gx, gy in ((8, 40, 30), (16, 20, 15), (32, 10, 8)):
        outputs = empty_outputs()
        cx, cy = gx * stride, gy * stride
        box = (cx - 50, cy - 60, cx + 50, cy + 60)
        put_face(outputs, stride, gx, gy, 0.9, box)
        dets = decode_outputs(outputs, info_640(), minimum_face_size=0)
        assert len(dets) == 1, stride
        np.testing.assert_allclose(dets[0].bbox, box, atol=1e-3)
        np.testing.assert_allclose(dets[0].landmarks, default_kps(box), atol=1e-3)
        assert dets[0].confidence == pytest.approx(0.9)


# ---------------------------------------------------------------------------
# 7-8. NMS
# ---------------------------------------------------------------------------

def test_nms_removes_overlapping_duplicate():
    boxes = np.array([[0, 0, 100, 100], [5, 5, 105, 105], [2, 0, 100, 98]], np.float32)
    scores = np.array([0.8, 0.9, 0.7], np.float32)
    assert nms(boxes, scores, 0.4).tolist() == [1]


def test_nms_preserves_separate_faces():
    boxes = np.array([[0, 0, 100, 100], [200, 0, 300, 100], [0, 200, 100, 300]], np.float32)
    scores = np.array([0.6, 0.9, 0.7], np.float32)
    assert nms(boxes, scores, 0.4).tolist() == [1, 2, 0]


def test_nms_is_deterministic_for_equal_scores():
    boxes = np.array([[0, 0, 10, 10], [1, 1, 11, 11]], np.float32)
    scores = np.array([0.5, 0.5], np.float32)
    assert nms(boxes, scores, 0.4).tolist() == [0]


def test_decode_applies_nms_and_sorts_by_confidence():
    outputs = empty_outputs()
    put_face(outputs, 16, 10, 10, 0.70, (120, 120, 200, 200))
    put_face(outputs, 16, 10, 10, 0.95, (122, 118, 202, 198), anchor=1)   # duplicate
    put_face(outputs, 32, 15, 15, 0.80, (440, 440, 520, 520))             # separate
    dets = decode_outputs(outputs, info_640(), minimum_face_size=0)
    assert [round(d.confidence, 2) for d in dets] == [0.95, 0.80]


def test_confidence_threshold_filters_before_nms():
    outputs = empty_outputs()
    put_face(outputs, 16, 10, 10, 0.49, (120, 120, 200, 200))
    put_face(outputs, 16, 30, 30, 0.51, (440, 440, 520, 520))
    dets = decode_outputs(outputs, info_640(), confidence_threshold=0.5, minimum_face_size=0)
    assert len(dets) == 1 and dets[0].confidence == pytest.approx(0.51)


# ---------------------------------------------------------------------------
# Preprocessing + 9. coordinate restoration
# ---------------------------------------------------------------------------

def test_preprocess_preserves_aspect_ratio_and_tensor_layout():
    image = np.full((720, 1280, 3), (10, 20, 30), np.uint8)   # BGR
    blob, info = preprocess(image, 640, 640)
    assert blob.shape == (1, 3, 640, 640) and blob.dtype == np.float32
    assert (info.resized_width, info.resized_height) == (640, 360)
    assert info.scale_x == pytest.approx(0.5) and info.scale_y == pytest.approx(0.5)
    # RGB order and (x - 127.5) / 128 normalization in the image region.
    np.testing.assert_allclose(blob[0, :, 100, 100], (np.array([30, 20, 10]) - 127.5) / 128.0)
    # Bottom padding is black.
    np.testing.assert_allclose(blob[0, :, 500, 100], (0 - 127.5) / 128.0)


def test_preprocess_portrait_pads_right():
    blob, info = preprocess(np.zeros((1280, 720, 3), np.uint8), 640, 640)
    assert (info.resized_width, info.resized_height) == (360, 640)


def test_coordinates_restore_to_original_image_after_resize():
    info = compute_letterbox(1280, 720, 640, 640)
    outputs = empty_outputs()
    net_box = (100, 100, 200, 220)
    put_face(outputs, 16, 9, 10, 0.9, net_box)
    dets = decode_outputs(outputs, info, minimum_face_size=0)
    assert len(dets) == 1
    np.testing.assert_allclose(dets[0].bbox, [200, 200, 400, 440], atol=1e-3)
    np.testing.assert_allclose(dets[0].landmarks, default_kps(net_box) * 2.0, atol=1e-3)


# ---------------------------------------------------------------------------
# 10. Clipping
# ---------------------------------------------------------------------------

def test_clip_boxes_limits_to_image_bounds():
    boxes = np.array([[-5, -10, 700, 500]], np.float32)
    np.testing.assert_array_equal(clip_boxes(boxes, 640, 480), [[0, 0, 640, 480]])


def test_decode_clips_box_and_landmarks_to_source_image():
    info = compute_letterbox(1280, 720, 640, 640)              # image occupies y < 360
    outputs = empty_outputs()
    net_box = (-20, 300, 60, 400)                              # crosses left and bottom
    put_face(outputs, 16, 1, 21, 0.9, net_box)
    dets = decode_outputs(outputs, info, minimum_face_size=0)
    assert len(dets) == 1
    x1, y1, x2, y2 = dets[0].bbox
    assert (x1, y2) == (0.0, 720.0)
    assert y1 == pytest.approx(600.0) and x2 == pytest.approx(120.0)
    assert (dets[0].landmarks[:, 0] >= 0).all() and (dets[0].landmarks[:, 1] <= 720).all()


# ---------------------------------------------------------------------------
# 11. Invalid images
# ---------------------------------------------------------------------------

@pytest.mark.parametrize('image', [
    None,
    'not an image',
    np.zeros((10, 10), np.uint8),
    np.zeros((10, 10, 4), np.uint8),
    np.zeros((10, 10, 3), np.float32),
    np.zeros((0, 10, 3), np.uint8),
])
def test_invalid_image_rejected(image):
    with pytest.raises(InvalidImageError):
        validate_image(image)


def test_detect_rejects_invalid_image_without_running_model():
    session = FakeSession(empty_outputs)
    detector = SCRFDDetector('unused.onnx', session=session)
    with pytest.raises(InvalidImageError):
        detector.detect(np.zeros((0, 0, 3), np.uint8))
    assert session.last_feed is None


# ---------------------------------------------------------------------------
# 12. Malformed outputs
# ---------------------------------------------------------------------------

def test_wrong_output_count_raises():
    with pytest.raises(ModelOutputError):
        split_outputs(empty_outputs()[:8], 640, 640)


def test_wrong_anchor_count_raises():
    outputs = empty_outputs()
    outputs[0] = np.zeros((12000, 1), np.float32)
    with pytest.raises(ModelOutputError, match='stride 8 scores'):
        decode_outputs(outputs, info_640())


def test_wrong_landmark_width_raises():
    outputs = empty_outputs()
    outputs[7] = np.zeros((3200, 8), np.float32)
    with pytest.raises(ModelOutputError, match='stride 16 landmarks'):
        decode_outputs(outputs, info_640())


def test_output_size_mismatch_with_input_size_raises():
    # Outputs for 640x640 but letterbox says 640x384.
    info = compute_letterbox(1280, 720, 640, 384)
    with pytest.raises(ModelOutputError):
        decode_outputs(empty_outputs(), info)


def test_logit_scores_rejected():
    outputs = empty_outputs()
    outputs[1][5, 0] = 4.2
    with pytest.raises(ModelOutputError, match='outside'):
        decode_outputs(outputs, info_640())


def test_non_finite_candidates_dropped():
    outputs = empty_outputs()
    put_face(outputs, 16, 10, 10, 0.9, (120, 120, 200, 200))
    put_face(outputs, 16, 30, 30, 0.9, (440, 440, 520, 520))
    outputs[4][anchor_index(16, 30, 30)][2] = np.inf          # bbox Inf
    put_face(outputs, 32, 5, 15, 0.9, (100, 440, 200, 520))
    outputs[8][anchor_index(32, 5, 15)][3] = np.nan           # stride-32 landmark NaN
    outputs[0][7, 0] = np.nan                                 # NaN score
    dets = decode_outputs(outputs, info_640(), minimum_face_size=0)
    assert len(dets) == 1
    np.testing.assert_allclose(dets[0].bbox, (120, 120, 200, 200), atol=1e-3)


def test_degenerate_box_rejected():
    outputs = empty_outputs()
    put_face(outputs, 16, 10, 10, 0.9, (160, 120, 160, 200))  # zero width
    assert decode_outputs(outputs, info_640(), minimum_face_size=0) == []


def test_detector_rejects_model_without_landmark_head():
    session = FakeSession(empty_outputs)
    session.get_outputs = lambda: [
        SimpleNamespace(name=f'o{i}', shape=[None, d]) for i, d in enumerate([1, 1, 1, 4, 4, 4])]
    with pytest.raises(ModelLoadError):
        SCRFDDetector('unused.onnx', session=session)


def test_detector_rejects_provider_fallback():
    with pytest.raises(ModelLoadError):
        SCRFDDetector('unused.onnx', execution_provider='CUDAExecutionProvider',
                      session=FakeSession(empty_outputs))


def test_detector_rejects_bad_settings():
    with pytest.raises(ValueError):
        SCRFDDetector('unused.onnx', input_width=600, session=FakeSession(empty_outputs))
    with pytest.raises(ValueError):
        SCRFDDetector('unused.onnx', confidence_threshold=1.5, session=FakeSession(empty_outputs))


# ---------------------------------------------------------------------------
# 13. Normalized bbox
# ---------------------------------------------------------------------------

def test_normalized_bbox():
    np.testing.assert_allclose(
        normalize_bbox(np.array([320, 180, 640, 540]), 1280, 720), [0.25, 0.25, 0.5, 0.75])
    np.testing.assert_allclose(
        normalize_bbox(np.array([0, 0, 1280, 720]), 1280, 720), [0, 0, 1, 1])


def test_detection_normalized_values_in_unit_range():
    outputs = empty_outputs()
    put_face(outputs, 16, 10, 10, 0.9, (120, 120, 200, 200))
    det = decode_outputs(outputs, info_640(), minimum_face_size=0)[0]
    np.testing.assert_allclose(det.normalized_bbox(640, 640), np.array(det.bbox) / 640)
    lm = det.normalized_landmarks(640, 640)
    assert lm.shape == (5, 2) and (lm >= 0).all() and (lm <= 1).all()


# ---------------------------------------------------------------------------
# 14. Minimum face size
# ---------------------------------------------------------------------------

def test_minimum_face_size_filter():
    outputs = empty_outputs()
    put_face(outputs, 8, 10, 10, 0.9, (75, 75, 85, 85))      # 10 px
    put_face(outputs, 16, 30, 30, 0.8, (440, 440, 520, 520))  # 80 px
    assert len(decode_outputs(outputs, info_640(), minimum_face_size=0)) == 2
    dets = decode_outputs(outputs, info_640(), minimum_face_size=20)
    assert len(dets) == 1 and dets[0].width == pytest.approx(80)


def test_minimum_face_size_measured_in_source_pixels():
    info = compute_letterbox(1280, 720, 640, 640)           # scale 0.5
    outputs = empty_outputs()
    put_face(outputs, 8, 10, 10, 0.9, (75, 75, 85, 85))      # 10 px net -> 20 px source
    assert len(decode_outputs(outputs, info, minimum_face_size=20)) == 1
    assert len(decode_outputs(outputs, info, minimum_face_size=21)) == 0


# ---------------------------------------------------------------------------
# End-to-end with a fake session, and with the real model when available
# ---------------------------------------------------------------------------

def test_detect_end_to_end_with_fake_session():
    def outputs_fn():
        outputs = empty_outputs()
        put_face(outputs, 16, 10, 10, 0.9, (100, 100, 200, 220))
        return outputs

    session = FakeSession(outputs_fn)
    detector = SCRFDDetector('unused.onnx', session=session)
    result = detector.detect(np.zeros((720, 1280, 3), np.uint8))
    assert session.last_feed['input.1'].shape == (1, 3, 640, 640)
    assert (result.image_width, result.image_height) == (1280, 720)
    assert len(result.detections) == 1
    np.testing.assert_allclose(result.detections[0].bbox, [200, 200, 400, 440], atol=1e-3)
    assert result.timing.total_ms >= result.timing.inference_ms >= 0


@pytest.mark.skipif(not MODEL_PATH.is_file(), reason='SCRFD model not installed')
def test_real_model_portrait_landmark_order():
    cv2 = pytest.importorskip('cv2')
    image = cv2.imread(str(TEST_IMAGE_DIR / 'test6.jpg'))
    if image is None:
        pytest.skip('test image not available')
    detector = SCRFDDetector(str(MODEL_PATH))
    assert detector.execution_provider == 'CPUExecutionProvider'
    result = detector.detect(image)
    assert len(result.detections) == 1
    det = result.detections[0]
    assert det.confidence > 0.8
    le, re, nose, lm, rm = det.landmarks
    assert le[0] < nose[0] < re[0]                  # image-left eye, nose, image-right eye
    assert lm[0] < rm[0]
    assert max(le[1], re[1]) < nose[1] < min(lm[1], rm[1])
    x1, y1, x2, y2 = det.bbox
    assert all(x1 <= p[0] <= x2 and y1 <= p[1] <= y2 for p in det.landmarks)


@pytest.mark.skipif(not MODEL_PATH.is_file(), reason='SCRFD model not installed')
def test_real_model_blank_image_has_no_faces():
    detector = SCRFDDetector(str(MODEL_PATH))
    assert detector.detect(np.zeros((480, 640, 3), np.uint8)).detections == []
