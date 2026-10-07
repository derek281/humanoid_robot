#!/usr/bin/env python3
"""Benchmark the full SCRFD detection pipeline (not just model inference).

Measures preprocessing, ONNX inference, decode/NMS and total latency per
call of ``SCRFDDetector.detect`` after warmup iterations.

Example:
    python3 tools/face_recognition/benchmark_scrfd.py \
        --image src/humanoid_perception/offline_pkg/06_TEST_IMAGES/test15.jpg \
        --iterations 100 --warmup 10 --output-json /tmp/scrfd_benchmark.json
"""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import sys

import cv2
import numpy as np

_SRC_PACKAGE = Path(__file__).resolve().parents[2] / 'src' / 'humanoid_perception'
if _SRC_PACKAGE.is_dir():
    sys.path.insert(0, str(_SRC_PACKAGE))

from humanoid_perception.scrfd_detector import SCRFDDetector, SCRFDError  # noqa: E402

DEFAULT_MODEL = (
    '/home/member1/robot_project/offline_packages/models/face_recognition/production/scrfd.onnx')


def parse_size(text):
    width, height = text.lower().split('x')
    return int(width), int(height)


def stats(values):
    arr = np.asarray(values, dtype=np.float64)
    return {
        'mean': round(float(arr.mean()), 3),
        'p50': round(float(np.percentile(arr, 50)), 3),
        'p95': round(float(np.percentile(arr, 95)), 3),
        'min': round(float(arr.min()), 3),
        'max': round(float(arr.max()), 3),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--image', required=True)
    parser.add_argument('--model', default=DEFAULT_MODEL)
    parser.add_argument('--input-size', type=parse_size, default=(640, 640), help='WxH')
    parser.add_argument('--provider', default='CPUExecutionProvider')
    parser.add_argument('--threads', type=int, default=0, help='ORT intra-op threads, 0=auto')
    parser.add_argument('--iterations', type=int, default=100)
    parser.add_argument('--warmup', type=int, default=10)
    parser.add_argument('--output-json', default=None, help='write results to this file')
    args = parser.parse_args()

    if args.iterations < 1 or args.warmup < 0:
        parser.error('--iterations must be >= 1 and --warmup >= 0')

    image = cv2.imread(args.image, cv2.IMREAD_COLOR)
    if image is None:
        print(f'FAIL: cannot read image {args.image}', file=sys.stderr)
        return 1
    try:
        detector = SCRFDDetector(
            args.model, input_width=args.input_size[0], input_height=args.input_size[1],
            execution_provider=args.provider, intra_op_num_threads=args.threads)
    except (SCRFDError, ValueError) as exc:
        print(f'FAIL: detector initialization: {exc}', file=sys.stderr)
        return 1

    for _ in range(args.warmup):
        detector.detect(image)

    pre, inf, post, total, faces = [], [], [], [], set()
    for _ in range(args.iterations):
        result = detector.detect(image)
        pre.append(result.timing.preprocess_ms)
        inf.append(result.timing.inference_ms)
        post.append(result.timing.postprocess_ms)
        total.append(result.timing.total_ms)
        faces.add(len(result.detections))

    total_stats = stats(total)
    report = {
        'timestamp_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'host': platform.node(),
        'cpu_count': os.cpu_count(),
        'image': args.image,
        'image_size': [image.shape[1], image.shape[0]],
        'detector': detector.describe(),
        'intra_op_num_threads': args.threads,
        'warmup': args.warmup,
        'iterations': args.iterations,
        'face_counts_observed': sorted(faces),
        'latency_ms': {
            'preprocess': stats(pre),
            'inference': stats(inf),
            'decode_nms': stats(post),
            'total': total_stats,
        },
        'approx_fps_mean': round(1000.0 / total_stats['mean'], 2),
        'approx_fps_p95': round(1000.0 / total_stats['p95'], 2),
    }

    print('=' * 78)
    print('SCRFD pipeline benchmark')
    print(f"image       : {args.image} ({image.shape[1]}x{image.shape[0]})")
    print(f"detector    : {report['detector']['input_size']} "
          f"{report['detector']['execution_provider']} threads={args.threads or 'auto'}")
    print(f'iterations  : {args.iterations} (after {args.warmup} warmup)')
    print(f"faces       : {report['face_counts_observed']}")
    print(f"{'stage':<12}{'mean':>9}{'p50':>9}{'p95':>9}{'min':>9}{'max':>9}  (ms)")
    for stage, values in report['latency_ms'].items():
        print(f"{stage:<12}{values['mean']:>9.2f}{values['p50']:>9.2f}{values['p95']:>9.2f}"
              f"{values['min']:>9.2f}{values['max']:>9.2f}")
    print(f"approx FPS  : {report['approx_fps_mean']} (mean), "
          f"{report['approx_fps_p95']} (p95)")

    if args.output_json:
        Path(args.output_json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output_json).write_text(json.dumps(report, indent=2) + '\n')
        print(f'saved       : {args.output_json}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
