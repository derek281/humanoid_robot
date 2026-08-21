#!/usr/bin/env bash

# Stop if command fails.
set -e

# Get script directory.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Package root is one level above 03_INSTALL_SCRIPTS.
PACKAGE_ROOT="$(dirname "$SCRIPT_DIR")"

# Wheel folder path.
WHEEL_DIR="$PACKAGE_ROOT/01_WHEELS"

# Requirements file path.
REQ_FILE="$PACKAGE_ROOT/02_REQUIREMENTS/requirements.txt"

# Print information.
echo "============================================================"
echo "Installing YOLO package set offline"
echo "Package root: $PACKAGE_ROOT"
echo "Wheel folder: $WHEEL_DIR"
echo "Requirements: $REQ_FILE"
echo "============================================================"

# Check files.
echo ""
echo "[1] Checking requirements file..."
ls -lh "$REQ_FILE"

echo ""
echo "[2] Checking wheel folder..."
ls -lh "$WHEEL_DIR" | head

echo ""
echo "[3] Installing wheels without internet..."
python3 -m pip install --no-index --find-links "$WHEEL_DIR" -r "$REQ_FILE"

echo ""
echo "[4] Testing imports..."
python3 "$SCRIPT_DIR/test_import_yolo.py"

echo ""
echo "YOLO offline install finished."
