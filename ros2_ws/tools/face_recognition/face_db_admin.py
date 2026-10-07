#!/usr/bin/env python3
"""Operator CLI for the shared face identity database (explicit actions only).

Examples (run from ros2_ws):
    python3 tools/face_recognition/face_db_admin.py info
    python3 tools/face_recognition/face_db_admin.py check --full
    python3 tools/face_recognition/face_db_admin.py create-person --name "Derek"
    python3 tools/face_recognition/face_db_admin.py enroll-image \
        --person-id psn_... --image path/to/face.jpg
    python3 tools/face_recognition/face_db_admin.py list-persons
    python3 tools/face_recognition/face_db_admin.py disable-person --person-id psn_... \
        --reason "left"
    python3 tools/face_recognition/face_db_admin.py revoke-embedding --embedding-id emb_...

Never prints embeddings. There is intentionally no generic SQL command.
"""

import argparse
import getpass
import json
from pathlib import Path
import sys

_SRC_PACKAGE = Path(__file__).resolve().parents[2] / 'src' / 'humanoid_perception'
if _SRC_PACKAGE.is_dir():
    sys.path.insert(0, str(_SRC_PACKAGE))

from humanoid_perception.face_identity_db import (  # noqa: E402
    DEFAULT_DATABASE_PATH, FaceDatabaseError, FaceIdentityDB)

MODEL_DIR = '/home/member1/robot_project/offline_packages/models/face_recognition/production'


def print_json(value):
    print(json.dumps(value, indent=2, default=str))


def cmd_info(db, args):
    stats = db.stats()
    print_json({'database': db.path, **stats.__dict__})


def cmd_check(db, args):
    ok, messages = db.integrity_check(full=args.full)
    print_json({'integrity_ok': ok, 'messages': messages,
                'schema_version': db.schema_version(), 'database_revision': db.revision()})
    return 0 if ok else 1


def cmd_list_persons(db, args):
    print_json([p.__dict__ for p in db.list_persons(include_disabled=not args.enabled_only)])


def cmd_list_embeddings(db, args):
    rows = []
    for record in db.list_embeddings(args.person_id):
        rows.append({k: v for k, v in record.__dict__.items() if k != 'embedding'})
    print_json(rows)


def cmd_audit(db, args):
    print_json(db.recent_audit_events(args.limit))


def cmd_create_person(db, args):
    metadata = json.loads(args.metadata) if args.metadata else {}
    person_id = db.create_person(args.name, metadata, args.requested_by, args.robot)
    print_json({'person_id': person_id, 'display_name': args.name,
                'database_revision': db.revision()})


def cmd_set_enabled(db, args, enabled):
    revision = db.set_person_enabled(args.person_id, enabled, args.reason, args.requested_by,
                                     args.robot)
    print_json({'person_id': args.person_id, 'enabled': enabled, 'database_revision': revision})


def cmd_revoke(db, args):
    revision = db.revoke_embedding(args.embedding_id, args.reason, args.requested_by, args.robot)
    print_json({'embedding_id': args.embedding_id, 'revoked': True,
                'database_revision': revision})


def cmd_enroll_image(db, args):
    import cv2
    from humanoid_perception.arcface_embedder import ArcFaceEmbedder
    from humanoid_perception.face_embedding_pipeline import extract_face_samples, FaceInput
    from humanoid_perception.face_enrollment_service import FaceEnrollmentService
    from humanoid_perception.face_quality import ENROLLMENT_QUALITY
    from humanoid_perception.scrfd_detector import SCRFDDetector

    image = cv2.imread(args.image, cv2.IMREAD_COLOR)
    if image is None:
        print(f'FAIL: cannot read image {args.image}', file=sys.stderr)
        return 1
    detections = SCRFDDetector(args.scrfd_model).detect(image).detections
    if not detections:
        print('FAIL: no face detected', file=sys.stderr)
        return 1
    if args.face_index is None and len(detections) != 1:
        print(f'FAIL: {len(detections)} faces detected; choose one with --face-index '
              '(0 = highest confidence)', file=sys.stderr)
        return 1
    detection = detections[args.face_index or 0]
    embedder = ArcFaceEmbedder(args.arcface_model)
    sample = extract_face_samples(
        image, [FaceInput(detection.bbox, detection.landmarks, detection.confidence)],
        embedder, quality_config=ENROLLMENT_QUALITY)[0]
    service = FaceEnrollmentService(db, embedder.model_id, embedder.model_sha256,
                                    args.conflict_threshold, source_robot=args.robot)
    outcome = service.enroll(args.person_id, sample,
                             source_camera=f'image:{Path(args.image).name}',
                             requested_by=args.requested_by,
                             override_conflict=args.override_conflict)
    print_json({'result': outcome.code, 'message': outcome.message,
                'embedding_id': outcome.embedding_id,
                'conflicting_person_id': outcome.conflicting_person_id,
                'conflict_similarity': round(outcome.conflict_similarity, 4),
                'quality_score': round(outcome.quality_score, 3),
                'database_revision': outcome.database_revision})
    return 0 if outcome.success else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--db', default=DEFAULT_DATABASE_PATH)
    parser.add_argument('--requested-by', default=getpass.getuser())
    parser.add_argument('--robot', default='asimov', help='source robot id for audit')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('info')
    p = sub.add_parser('check')
    p.add_argument('--full', action='store_true')
    p = sub.add_parser('list-persons')
    p.add_argument('--enabled-only', action='store_true')
    p = sub.add_parser('list-embeddings')
    p.add_argument('--person-id', default=None)
    p = sub.add_parser('audit')
    p.add_argument('--limit', type=int, default=20)
    p = sub.add_parser('create-person')
    p.add_argument('--name', required=True)
    p.add_argument('--metadata', default='', help='JSON object')
    for name in ('enable-person', 'disable-person'):
        p = sub.add_parser(name)
        p.add_argument('--person-id', required=True)
        p.add_argument('--reason', default='')
    p = sub.add_parser('revoke-embedding')
    p.add_argument('--embedding-id', required=True)
    p.add_argument('--reason', default='')
    p = sub.add_parser('enroll-image')
    p.add_argument('--person-id', required=True)
    p.add_argument('--image', required=True)
    p.add_argument('--face-index', type=int, default=None)
    p.add_argument('--override-conflict', action='store_true')
    p.add_argument('--conflict-threshold', type=float, default=0.50)
    p.add_argument('--scrfd-model', default=f'{MODEL_DIR}/scrfd.onnx')
    p.add_argument('--arcface-model', default=f'{MODEL_DIR}/arcface.onnx')
    args = parser.parse_args()

    try:
        db = FaceIdentityDB(args.db, create=args.command in ('info', 'create-person', 'check'))
    except FaceDatabaseError as exc:
        print(f'FAIL: {type(exc).__name__}: {exc}', file=sys.stderr)
        return 1
    try:
        handlers = {
            'info': cmd_info, 'check': cmd_check, 'list-persons': cmd_list_persons,
            'list-embeddings': cmd_list_embeddings, 'audit': cmd_audit,
            'create-person': cmd_create_person, 'revoke-embedding': cmd_revoke,
            'enroll-image': cmd_enroll_image,
            'enable-person': lambda d, a: cmd_set_enabled(d, a, True),
            'disable-person': lambda d, a: cmd_set_enabled(d, a, False),
        }
        return handlers[args.command](db, args) or 0
    except (FaceDatabaseError, ValueError) as exc:
        print(f'FAIL: {type(exc).__name__}: {exc}', file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == '__main__':
    sys.exit(main())
