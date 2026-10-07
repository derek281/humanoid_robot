#!/usr/bin/env python3
"""Run the SCRFD face detector on image files, independently of ROS.

Example:
    python3 tools/face_recognition/test_scrfd_image.py \
        --image src/humanoid_perception/offline_pkg/06_TEST_IMAGES/test6.jpg

Reports image size, face count, confidence, bbox, normalized bbox and all
five landmarks per face, and writes an annotated image. Exit code is 0 on
success, 1 if any image fails to load or detect, 2 if --expect-faces fails.
"""

import argparse
import json
from pathlib import Path
import sys

import cv2

_SRC_PACKAGE = Path(__file__).resolve().parents[2] / 'src' / 'humanoid_perception'
if _SRC_PACKAGE.is_dir():
    sys.path.insert(0, str(_SRC_PACKAGE))

from humanoid_perception.face_detection_visualizer import draw_face_detections  # noqa: E402
from humanoid_perception.scrfd_detector import (  # noqa: E402
    DEFAULT_CONFIDENCE_THRESHOLD,
    DEFAULT_MINIMUM_FACE_SIZE,
    DEFAULT_NMS_THRESHOLD,
    LANDMARK_NAMES,
    SCRFDDetector,
    SCRFDError,
)

DEFAULT_MODEL = (
    '/home/member1/robot_project/offline_packages/models/face_recognition/production/scrfd.onnx')
DEFAULT_OUTPUT_DIR = '/tmp/humanoid_scrfd_outputs'


def parse_size(text):
    width, height = text.lower().split('x')
    return int(width), int(height)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--image', nargs='+', required=True, help='image file(s)')
    parser.add_argument('--model', default=DEFAULT_MODEL)
    parser.add_argument('--input-size', type=parse_size, default=(640, 640), help='WxH')
    parser.add_argument('--confidence', type=float, default=DEFAULT_CONFIDENCE_THRESHOLD)
    parser.add_argument('--nms', type=float, default=DEFAULT_NMS_THRESHOLD)
    parser.add_argument('--min-face-size', type=float, default=DEFAULT_MINIMUM_FACE_SIZE)
    parser.add_argument('--provider', default='CPUExecutionProvider')
    parser.add_argument('--threads', type=int, default=0, help='ORT intra-op threads, 0=auto')
    parser.add_argument('--output-dir', default=DEFAULT_OUTPUT_DIR)
    parser.add_argument('--expect-faces', type=int, default=None,
                        help='exit 2 unless every image has exactly this many faces')
    parser.add_argument('--json', action='store_true', help='print JSON instead of text')
    return parser.parse_args()


def result_to_dict(path, result, output_path):
    faces = []
    for det in result.detections:
        faces.append({
            'confidence': round(det.confidence, 4),
            'bbox': [round(float(v), 2) for v in det.bbox],
            'bbox_normalized': [
                round(float(v), 5)
                for v in det.normalized_bbox(result.image_width, result.image_height)],
            'landmarks': {
                name: [round(float(x), 2), round(float(y), 2)]
                for name, (x, y) in zip(LANDMARK_NAMES, det.landmarks)},
        })
    return {
        'image': str(path),
        'image_size': [result.image_width, result.image_height],
        'resized_size': [result.letterbox.resized_width, result.letterbox.resized_height],
        'face_count': len(faces),
        'faces': faces,
        'timing_ms': {
            'preprocess': round(result.timing.preprocess_ms, 2),
            'inference': round(result.timing.inference_ms, 2),
            'postprocess': round(result.timing.postprocess_ms, 2),
            'total': round(result.timing.total_ms, 2),
        },
        'annotated_image': str(output_path),
    }


def print_report(report):
    print('-' * 78)
    print(f"image          : {report['image']}")
    print(f"image size     : {report['image_size'][0]}x{report['image_size'][1]}"
          f"  (letterboxed to {report['resized_size'][0]}x{report['resized_size'][1]})")
    print(f"faces          : {report['face_count']}")
    for index, face in enumerate(report['faces']):
        print(f"  [{index}] confidence={face['confidence']:.4f}")
        print(f"      bbox xyxy      = {face['bbox']}")
        print(f"      bbox normalized= {face['bbox_normalized']}")
        for name, point in face['landmarks'].items():
            print(f'      {name:<19}= {point}')
    t = report['timing_ms']
    print(f"timing ms      : preprocess={t['preprocess']} inference={t['inference']} "
          f"postprocess={t['postprocess']} total={t['total']}")
    print(f"annotated image: {report['annotated_image']}")


def main():
    args = parse_args()
    try:
        detector = SCRFDDetector(
            args.model,
            input_width=args.input_size[0],
            input_height=args.input_size[1],
            confidence_threshold=args.confidence,
            nms_threshold=args.nms,
            minimum_face_size=args.min_face_size,
            execution_provider=args.provider,
            intra_op_num_threads=args.threads,
        )
    except (SCRFDError, ValueError) as exc:
        print(f'FAIL: detector initialization: {exc}', file=sys.stderr)
        return 1

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if not args.json:
        print('=' * 78)
        print('SCRFD standalone image test')
        for key, value in detector.describe().items():
            print(f'{key:<21}: {value}')

    reports, failed, mismatched = [], False, False
    for image_path in args.image:
        path = Path(image_path)
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if image is None:
            print(f'FAIL: cannot read image {path}', file=sys.stderr)
            failed = True
            continue
        try:
            result = detector.detect(image)
        except SCRFDError as exc:
            print(f'FAIL: detection on {path}: {exc}', file=sys.stderr)
            failed = True
            continue

        output_path = output_dir / f'{path.stem}_scrfd.jpg'
        annotated = draw_face_detections(
            image, result.detections, status_text=f'faces={len(result.detections)}')
        cv2.imwrite(str(output_path), annotated)

        report = result_to_dict(path, result, output_path)
        reports.append(report)
        if args.expect_faces is not None and report['face_count'] != args.expect_faces:
            mismatched = True
        if not args.json:
            print_report(report)

    if args.json:
        print(json.dumps(reports, indent=2))
    else:
        print('=' * 78)
        print(f'images processed: {len(reports)}/{len(args.image)}')

    if failed:
        return 1
    if mismatched:
        print(f'FAIL: expected {args.expect_faces} face(s) per image', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
