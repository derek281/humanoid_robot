#!/usr/bin/env bash

set -e

PACKAGE_ROOT="/offline_pkg"

MANIFEST_DIR="$PACKAGE_ROOT/00_MANIFEST"
WHEEL_DIR="$PACKAGE_ROOT/01_WHEELS"
REQ_FILE="$PACKAGE_ROOT/02_REQUIREMENTS/requirements.txt"
LOG_DIR="$PACKAGE_ROOT/04_TEST_LOGS"
MODEL_DIR="$PACKAGE_ROOT/05_MODELS"
IMAGE_DIR="$PACKAGE_ROOT/06_TEST_IMAGES"

mkdir -p "$MANIFEST_DIR" "$WHEEL_DIR" "$LOG_DIR" "$MODEL_DIR" "$IMAGE_DIR"

echo "============================================================"
echo "YOLO online download script"
echo "Package root: $PACKAGE_ROOT"
echo "Wheel dir:    $WHEEL_DIR"
echo "Req file:     $REQ_FILE"
echo "Model dir:    $MODEL_DIR"
echo "Image dir:    $IMAGE_DIR"
echo "============================================================"

echo ""
echo "[1] Check Python version"
python3 --version

echo ""
echo "[2] Upgrade pip download tools"
python3 -m pip install --upgrade pip setuptools wheel

echo ""
echo "[3] Download Python wheels for offline install"
python3 -m pip download \
  --dest "$WHEEL_DIR" \
  --only-binary=:all: \
  -r "$REQ_FILE"

echo ""
echo "[4] Download YOLOv8 nano model"
wget -O "$MODEL_DIR/yolov8n.pt" \
  https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt

echo ""
echo "[5] Download YOLO test image"
wget -O "$IMAGE_DIR/bus.jpg" \
  https://github.com/ultralytics/ultralytics/raw/main/ultralytics/assets/bus.jpg

echo ""
echo "[6] Generate SHA256 checksum file"
cd "$PACKAGE_ROOT"
find 01_WHEELS 05_MODELS 06_TEST_IMAGES -type f -print0 | sort -z | xargs -0 sha256sum > "$MANIFEST_DIR/sha256sum.txt"

echo ""
echo "[7] Count downloaded files"
echo "Wheel files:"
find "$WHEEL_DIR" -type f | wc -l

echo "Model files:"
find "$MODEL_DIR" -type f | wc -l

echo "Test image files:"
find "$IMAGE_DIR" -type f | wc -l

echo ""
echo "YOLO online download finished successfully."