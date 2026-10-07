#!/usr/bin/env python3
"""Benchmark the full face pipeline: SCRFD + Bundles 3-7 per-frame stages.

Recognition is forced on every frame (worst case; in operation stable tracks
are re-checked only every ``stable_recognition_interval_sec``). The gallery is
a TEMPORARY database: the image's face enrolled as one person plus
synthetic random identities to set the gallery size. The shared database is
never touched.

Example (run from ros2_ws):
    python3 tools/face_recognition/benchmark_face_pipeline.py \
        --image src/humanoid_perception/offline_pkg/06_TEST_IMAGES/test6.jpg \
        --gallery-persons 200 --samples-per-person 5 --output-json /tmp/face_pipeline.json
"""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import sys
import tempfile
import time

import cv2
import numpy as np

_SRC_PACKAGE = Path(__file__).resolve().parents[2] / 'src' / 'humanoid_perception'
if _SRC_PACKAGE.is_dir():
    sys.path.insert(0, str(_SRC_PACKAGE))

from humanoid_perception.arcface_embedder import ArcFaceEmbedder  # noqa: E402
from humanoid_perception.face_embedding_pipeline import (  # noqa: E402
    extract_face_samples, FaceInput)
from humanoid_perception.face_identity_db import FaceIdentityDB  # noqa: E402
from humanoid_perception.face_matcher import FaceMatcher  # noqa: E402
from humanoid_perception.face_observation_pipeline import (  # noqa: E402
    DetectionInput, FaceObservationPipeline, PipelineConfig)
from humanoid_perception.face_readiness import (  # noqa: E402
    DatabaseHealthMonitor, ModelIntegrityMonitor)
from humanoid_perception.face_recognition_policy import RecognitionPolicy  # noqa: E402
from humanoid_perception.scrfd_detector import SCRFDDetector  # noqa: E402

MODEL_DIR = '/home/member1/robot_project/offline_packages/models/face_recognition/production'


def stats(values):
    arr = np.asarray(values, dtype=np.float64)
    return {'mean': round(float(arr.mean()), 3), 'p50': round(float(np.percentile(arr, 50)), 3),
            'p95': round(float(np.percentile(arr, 95)), 3), 'max': round(float(arr.max()), 3)}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--image', required=True)
    parser.add_argument('--scrfd-model', default=f'{MODEL_DIR}/scrfd.onnx')
    parser.add_argument('--arcface-model', default=f'{MODEL_DIR}/arcface.onnx')
    parser.add_argument('--scrfd-threads', type=int, default=4)
    parser.add_argument('--arcface-threads', type=int, default=2)
    parser.add_argument('--gallery-persons', type=int, default=200)
    parser.add_argument('--samples-per-person', type=int, default=5)
    parser.add_argument('--iterations', type=int, default=50)
    parser.add_argument('--warmup', type=int, default=5)
    parser.add_argument('--output-json', default=None)
    args = parser.parse_args()

    image = cv2.imread(args.image, cv2.IMREAD_COLOR)
    if image is None:
        print(f'FAIL: cannot read {args.image}', file=sys.stderr)
        return 1
    detector = SCRFDDetector(args.scrfd_model, intra_op_num_threads=args.scrfd_threads)
    embedder = ArcFaceEmbedder(args.arcface_model, intra_op_num_threads=args.arcface_threads)

    with tempfile.TemporaryDirectory(prefix='face_bench_') as tmp:
        db = FaceIdentityDB(os.path.join(tmp, 'face_identity.db'))
        first = detector.detect(image).detections
        if not first:
            print('FAIL: no face in benchmark image', file=sys.stderr)
            return 1
        sample = extract_face_samples(
            image, [FaceInput(first[0].bbox, first[0].landmarks, first[0].confidence)],
            embedder)[0]
        person = db.create_person('Benchmark subject')
        db.add_embedding(person, sample.embedding.embedding, embedder.model_id,
                         embedder.model_sha256)
        rng = np.random.default_rng(0)
        for i in range(args.gallery_persons - 1):        # synthetic gallery, temp DB only
            pid = db.create_person(f'synthetic {i}')
            for _ in range(args.samples_per_person):
                vec = rng.standard_normal(512)
                db.add_embedding(pid, (vec / np.linalg.norm(vec)).astype(np.float32),
                                 embedder.model_id, embedder.model_sha256)

        matcher = FaceMatcher(db, embedder.model_sha256, revision_poll_interval_sec=1.0)
        pipeline = FaceObservationPipeline(
            embedder, matcher, RecognitionPolicy(), None,
            ModelIntegrityMonitor(args.arcface_model, embedder.model_sha256,
                                  embedder.model_sha256),
            DatabaseHealthMonitor(db),
            PipelineConfig(stable_recognition_interval_sec=0.0))

        rows = {k: [] for k in ('detection', 'tracking', 'alignment', 'arcface', 'matching',
                                'pipeline_total', 'end_to_end')}
        known = 0
        for i in range(args.warmup + args.iterations):
            t0 = time.perf_counter()
            result = detector.detect(image)
            t1 = time.perf_counter()
            dets = [DetectionInput(d.bbox, d.landmarks, d.confidence) for d in result.detections]
            frame = pipeline.process_frame(image, dets, image.shape[1], image.shape[0], t1)
            t2 = time.perf_counter()
            if i < args.warmup:
                continue
            timing = frame.timing
            rows['detection'].append((t1 - t0) * 1000.0)
            rows['tracking'].append(timing.tracking_ms)
            rows['alignment'].append(timing.alignment_ms)
            rows['arcface'].append(timing.embedding_ms)
            rows['matching'].append(timing.matching_ms)
            rows['pipeline_total'].append(timing.total_ms)
            rows['end_to_end'].append((t2 - t0) * 1000.0)
            known += sum(o.recognition_state == 'KNOWN' for o in frame.observations)
        gallery = matcher.state
        db.close()

    report = {
        'timestamp_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'host': platform.node(), 'cpu_count': os.cpu_count(),
        'image': args.image, 'image_size': [image.shape[1], image.shape[0]],
        'faces_per_frame': len(first),
        'gallery_persons': gallery.matchable_person_count,
        'gallery_embeddings': gallery.compatible_embedding_count,
        'scrfd_threads': args.scrfd_threads, 'arcface_threads': args.arcface_threads,
        'iterations': args.iterations, 'warmup': args.warmup,
        'recognition_forced_every_frame': True,
        'known_decisions': known,
        'latency_ms': {k: stats(v) for k, v in rows.items()},
    }
    report['approx_fps_end_to_end'] = round(1000.0 / report['latency_ms']['end_to_end']['mean'], 2)

    print('=' * 78)
    print('Face pipeline benchmark (recognition forced every frame)')
    print(f"image {args.image} {image.shape[1]}x{image.shape[0]}, faces/frame={len(first)}, "
          f"gallery {report['gallery_persons']} persons / {report['gallery_embeddings']} "
          f"embeddings, threads scrfd={args.scrfd_threads} arcface={args.arcface_threads}")
    print(f"{'stage':<16}{'mean':>9}{'p50':>9}{'p95':>9}{'max':>9}  (ms)")
    for stage, values in report['latency_ms'].items():
        print(f"{stage:<16}{values['mean']:>9.2f}{values['p50']:>9.2f}{values['p95']:>9.2f}"
              f"{values['max']:>9.2f}")
    print(f"approx end-to-end FPS: {report['approx_fps_end_to_end']}  "
          f"(KNOWN decisions: {known}/{args.iterations})")
    if args.output_json:
        Path(args.output_json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output_json).write_text(json.dumps(report, indent=2) + '\n')
        print(f'saved: {args.output_json}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
