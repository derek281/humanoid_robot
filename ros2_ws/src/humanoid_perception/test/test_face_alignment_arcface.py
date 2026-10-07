"""Bundle 3 tests: five-point alignment + ArcFace embedding (no ROS required)."""

from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from humanoid_perception.arcface_embedder import (
    ARCFACE_EMBEDDING_DIM,
    ArcFaceEmbedder,
    EMBED_INVALID_INPUT,
    EMBED_NON_FINITE,
    EMBED_ZERO_NORM,
    l2_normalize,
    ModelHashMismatchError,
    preprocess_aligned,
)
from humanoid_perception.face_alignment import (
    ALIGN_BAD_IMAGE,
    ALIGN_BAD_SHAPE,
    ALIGN_DEGENERATE,
    ALIGN_FIT_ERROR,
    ALIGN_NON_FINITE,
    ALIGN_ORDER,
    align_face,
    apply_transform,
    ARCFACE_TEMPLATE_112,
    estimate_similarity_transform,
)
from humanoid_perception.onnx_session import ModelLoadError


MODEL_DIR = Path('/home/member1/robot_project/offline_packages/models/face_recognition/production')
ARCFACE_PATH = MODEL_DIR / 'arcface.onnx'
SCRFD_PATH = MODEL_DIR / 'scrfd.onnx'
TEST_IMAGE_DIR = Path(__file__).resolve().parents[1] / 'offline_pkg' / '06_TEST_IMAGES'
HAVE_MODELS = ARCFACE_PATH.is_file() and SCRFD_PATH.is_file()


def similarity(points, scale, degrees, tx, ty):
    theta = np.radians(degrees)
    rot = np.array([[np.cos(theta), -np.sin(theta)], [np.sin(theta), np.cos(theta)]])
    return (scale * np.asarray(points, float) @ rot.T) + [tx, ty]


def textured_image(height=480, width=640):
    rng = np.random.default_rng(0)
    return rng.integers(0, 255, (height, width, 3), dtype=np.uint8)


# ---------------------------------------------------------------------------
# Alignment
# ---------------------------------------------------------------------------

def test_similarity_transform_recovers_known_transform():
    src = similarity(ARCFACE_TEMPLATE_112, 2.5, 20.0, 100.0, 50.0)
    matrix = estimate_similarity_transform(src, ARCFACE_TEMPLATE_112)
    np.testing.assert_allclose(apply_transform(matrix, src), ARCFACE_TEMPLATE_112, atol=1e-9)
    assert np.hypot(matrix[0, 0], matrix[1, 0]) == pytest.approx(1 / 2.5)


def test_valid_alignment_maps_landmarks_onto_template():
    landmarks = similarity(ARCFACE_TEMPLATE_112, 2.0, 15.0, 200.0, 100.0)
    result = align_face(textured_image(), landmarks)
    assert result.valid, result.reason
    assert result.aligned.shape == (112, 112, 3) and result.aligned.dtype == np.uint8
    assert result.rms_error_px == pytest.approx(0.0, abs=1e-6)
    assert result.rotation_deg == pytest.approx(-15.0, abs=1e-6)   # undoes the roll
    assert result.interocular_px == pytest.approx(2.0 * 35.24, abs=0.1)


def test_alignment_produces_same_pixels_as_direct_warp():
    image = textured_image()
    landmarks = similarity(ARCFACE_TEMPLATE_112, 1.5, -10.0, 250.0, 120.0)
    result = align_face(image, landmarks)
    expected = cv2.warpAffine(image, result.matrix, (112, 112), flags=cv2.INTER_LINEAR)
    np.testing.assert_array_equal(result.aligned, expected)


def test_alignment_is_not_a_bbox_crop():
    # A face rolled 30 degrees must come out upright: eye row horizontal.
    landmarks = similarity(ARCFACE_TEMPLATE_112, 2.0, 30.0, 300.0, 100.0)
    result = align_face(textured_image(), landmarks)
    mapped = apply_transform(result.matrix, landmarks)
    assert abs(mapped[0, 1] - mapped[1, 1]) < 0.5


def test_alignment_accepts_flat_ten_values():
    landmarks = similarity(ARCFACE_TEMPLATE_112, 2.0, 0.0, 100.0, 100.0).reshape(-1)
    assert align_face(textured_image(), landmarks).valid


def test_alignment_is_deterministic():
    image = textured_image()
    landmarks = similarity(ARCFACE_TEMPLATE_112, 1.7, 7.0, 150.0, 90.0) + 0.3
    first, second = align_face(image, landmarks), align_face(image, landmarks)
    np.testing.assert_array_equal(first.matrix, second.matrix)
    np.testing.assert_array_equal(first.aligned, second.aligned)


@pytest.mark.parametrize('landmarks', [
    np.zeros((4, 2)), np.zeros((5, 3)), np.zeros((6, 2)), np.zeros(9), 'bad', [[1, 2], [3]],
])
def test_invalid_landmark_dimensions(landmarks):
    result = align_face(textured_image(), landmarks)
    assert not result.valid and result.reason == ALIGN_BAD_SHAPE and result.aligned is None


@pytest.mark.parametrize('bad', [np.nan, np.inf, -np.inf])
def test_non_finite_landmarks_rejected(bad):
    landmarks = similarity(ARCFACE_TEMPLATE_112, 2.0, 0.0, 100.0, 100.0)
    landmarks[2, 1] = bad
    result = align_face(textured_image(), landmarks)
    assert not result.valid and result.reason == ALIGN_NON_FINITE


def test_degenerate_landmarks_rejected():
    image = textured_image()
    assert align_face(image, np.full((5, 2), 50.0)).reason == ALIGN_DEGENERATE
    # Profile view: both eyes collapsed together (as SCRFD outputs on test5.jpg).
    profile = np.array([[523.5, 171.6], [522.7, 171.6], [526.7, 179.2],
                        [520.7, 185.8], [520.3, 186.1]])
    assert align_face(image, profile).reason == ALIGN_DEGENERATE
    # Eyes far apart relative to mouth (ratio > max).
    squashed = np.array([[0, 100], [300, 100], [150, 101], [140, 102], [160, 102]], float)
    assert align_face(image, squashed).reason == ALIGN_DEGENERATE


def test_mirrored_landmark_order_rejected():
    landmarks = similarity(ARCFACE_TEMPLATE_112, 2.0, 0.0, 100.0, 100.0)
    swapped = landmarks[[1, 0, 2, 4, 3]]          # left/right swapped
    assert align_face(textured_image(), swapped).reason == ALIGN_ORDER


def test_high_residual_geometry_rejected():
    landmarks = similarity(ARCFACE_TEMPLATE_112, 2.0, 0.0, 100.0, 100.0)
    landmarks[2] += [70.0, -50.0]                # nose far off the face
    result = align_face(textured_image(), landmarks)
    assert result.reason == ALIGN_FIT_ERROR and result.rms_error_px > 10.0


def test_invalid_image_rejected():
    landmarks = similarity(ARCFACE_TEMPLATE_112, 2.0, 0.0, 100.0, 100.0)
    for image in (None, np.zeros((10, 10), np.uint8), np.zeros((10, 10, 3), np.float32)):
        assert align_face(image, landmarks).reason == ALIGN_BAD_IMAGE


# ---------------------------------------------------------------------------
# ArcFace preprocessing / embedding (fake session)
# ---------------------------------------------------------------------------

class FakeArcSession:

    def __init__(self, output_fn=None, out_dim=512, in_shape=('None', 3, 112, 112)):
        self.output_fn = output_fn or (lambda blob: np.tile(
            np.arange(1, 513, dtype=np.float32), (blob.shape[0], 1)))
        self.out_dim = out_dim
        self.in_shape = list(in_shape)
        self.calls = 0

    def get_inputs(self):
        return [SimpleNamespace(name='input.1', shape=self.in_shape)]

    def get_outputs(self):
        return [SimpleNamespace(name='683', shape=[1, self.out_dim])]

    def get_providers(self):
        return ['CPUExecutionProvider']

    def run(self, names, feed):
        self.calls += 1
        return [self.output_fn(feed['input.1'])]


def make_embedder(session, **kwargs):
    return ArcFaceEmbedder('/nonexistent/w600k_r50.onnx', session=session,
                           model_sha256='ab' * 32, **kwargs)


def test_arcface_tensor_shape_and_rgb_normalization():
    face = np.zeros((112, 112, 3), np.uint8)
    face[..., 0] = 255                              # pure blue in BGR
    blob = preprocess_aligned([face])
    assert blob.shape == (1, 3, 112, 112) and blob.dtype == np.float32
    np.testing.assert_allclose(blob[0, 0], -1.0)    # R
    np.testing.assert_allclose(blob[0, 1], -1.0)    # G
    np.testing.assert_allclose(blob[0, 2], 1.0)     # B


def test_preprocess_rejects_wrong_crop():
    with pytest.raises(ValueError):
        preprocess_aligned([np.zeros((100, 112, 3), np.uint8)])


def test_embedding_is_512d_finite_and_unit_norm():
    result = make_embedder(FakeArcSession()).embed(np.zeros((112, 112, 3), np.uint8))
    assert result.valid and result.reason == 'OK'
    assert result.embedding.shape == (ARCFACE_EMBEDDING_DIM,)
    assert result.embedding.dtype == np.float32
    assert np.isfinite(result.embedding).all()
    assert np.linalg.norm(result.embedding) == pytest.approx(1.0, abs=1e-5)
    assert result.model_id == 'w600k_r50' and result.model_sha256 == 'ab' * 32
    assert 'embedding' not in repr(result)          # biometric vector not in repr


def test_l2_normalize_rejects_bad_vectors():
    assert l2_normalize(np.ones(511))[2] == 'INVALID_OUTPUT_SHAPE'
    vec = np.ones(512)
    vec[3] = np.nan
    assert l2_normalize(vec)[2] == EMBED_NON_FINITE
    assert l2_normalize(np.zeros(512))[2] == EMBED_ZERO_NORM


def test_non_finite_model_output_marks_invalid():
    embedder = make_embedder(FakeArcSession(lambda b: np.full((b.shape[0], 512), np.inf)))
    result = embedder.embed(np.zeros((112, 112, 3), np.uint8))
    assert not result.valid and result.reason == EMBED_NON_FINITE and result.embedding is None


def test_invalid_aligned_input_marks_invalid_without_inference():
    session = FakeArcSession()
    result = make_embedder(session).embed(np.zeros((64, 64, 3), np.uint8))
    assert not result.valid and result.reason == EMBED_INVALID_INPUT and session.calls == 0


def test_batch_keeps_order_and_isolates_bad_inputs():
    good = np.zeros((112, 112, 3), np.uint8)
    results = make_embedder(FakeArcSession()).embed_batch([good, None, good])
    assert [r.valid for r in results] == [True, False, True]


def test_wrong_output_dimension_rejected_at_load():
    with pytest.raises(ModelLoadError):
        make_embedder(FakeArcSession(out_dim=128))


def test_wrong_input_shape_rejected_at_load():
    with pytest.raises(ModelLoadError):
        make_embedder(FakeArcSession(in_shape=(1, 3, 128, 128)))


def test_expected_hash_mismatch_rejected():
    with pytest.raises(ModelHashMismatchError):
        make_embedder(FakeArcSession(), expected_sha256='cd' * 32)


def test_missing_model_file_rejected():
    with pytest.raises(ModelLoadError):
        ArcFaceEmbedder('/nonexistent/arcface.onnx')


# ---------------------------------------------------------------------------
# Real models (skipped when the offline model repository is absent)
# ---------------------------------------------------------------------------

@pytest.fixture(scope='module')
def real_pipeline():
    from humanoid_perception.scrfd_detector import SCRFDDetector
    return SCRFDDetector(str(SCRFD_PATH)), ArcFaceEmbedder(str(ARCFACE_PATH))


@pytest.mark.skipif(not HAVE_MODELS, reason='face models not installed')
def test_real_arcface_model_metadata(real_pipeline):
    _, embedder = real_pipeline
    assert embedder.model_id == 'w600k_r50'
    assert len(embedder.model_sha256) == 64
    assert embedder.execution_provider == 'CPUExecutionProvider'


@pytest.mark.skipif(not HAVE_MODELS, reason='face models not installed')
def test_real_image_detect_align_embed_is_deterministic(real_pipeline):
    detector, embedder = real_pipeline
    image = cv2.imread(str(TEST_IMAGE_DIR / 'test6.jpg'))
    if image is None:
        pytest.skip('test image not available')
    detection = detector.detect(image).detections[0]
    aligned = align_face(image, detection.landmarks)
    assert aligned.valid and aligned.aligned.shape == (112, 112, 3)
    assert aligned.rms_error_px < 3.0
    first, second = embedder.embed(aligned.aligned), embedder.embed(aligned.aligned)
    assert first.valid and first.embedding.shape == (512,)
    assert np.isfinite(first.embedding).all()
    assert np.linalg.norm(first.embedding) == pytest.approx(1.0, abs=1e-5)
    assert float(first.embedding @ second.embedding) > 0.99999
    # Batch inference matches single inference.
    batch = embedder.embed_batch([aligned.aligned, aligned.aligned])
    assert float(batch[0].embedding @ first.embedding) > 0.9999


@pytest.mark.skipif(not HAVE_MODELS, reason='face models not installed')
def test_real_image_same_face_more_similar_than_other_face(real_pipeline):
    detector, embedder = real_pipeline
    images = [cv2.imread(str(TEST_IMAGE_DIR / name)) for name in ('test6.jpg', 'test16.jpg')]
    if any(image is None for image in images):
        pytest.skip('test images not available')
    embeddings = []
    for image in images:
        det = detector.detect(image).detections[0]
        embeddings.append(embedder.embed(align_face(image, det.landmarks).aligned).embedding)
    # Same face, slightly perturbed (brightness + 2 px shift) vs a different person.
    image = images[0]
    shifted = np.clip(np.roll(image, 2, axis=1).astype(np.int16) + 12, 0, 255).astype(np.uint8)
    det = detector.detect(shifted).detections[0]
    perturbed = embedder.embed(align_face(shifted, det.landmarks).aligned).embedding
    same = float(embeddings[0] @ perturbed)
    other = float(embeddings[0] @ embeddings[1])
    assert same > 0.9 and same > other + 0.3
