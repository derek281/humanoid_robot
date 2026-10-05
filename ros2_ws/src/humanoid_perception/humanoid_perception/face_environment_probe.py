#!/usr/bin/env python3

import platform
import sys


def check_module(label, module_name):
    try:
        module = __import__(module_name)
        version = getattr(module, "__version__", "UNKNOWN")
        path = getattr(module, "__file__", "UNKNOWN")

        print(
            f"[PASS] {label:<20} "
            f"version={version} "
            f"path={path}"
        )

        return True

    except Exception as exc:
        print(
            f"[FAIL] {label:<20} "
            f"{type(exc).__name__}: {exc}"
        )

        return False


def main():
    print()
    print("=" * 72)
    print("HUMANOID FACIAL RECOGNITION ENVIRONMENT PROBE")
    print("=" * 72)

    print(f"Python:       {sys.version.split()[0]}")
    print(f"Executable:   {sys.executable}")
    print(f"Architecture: {platform.machine()}")
    print()

    checks = []

    checks.append(check_module("NumPy", "numpy"))
    checks.append(check_module("OpenCV", "cv2"))
    checks.append(check_module("rclpy", "rclpy"))
    checks.append(check_module("sensor_msgs", "sensor_msgs"))
    checks.append(check_module("cv_bridge", "cv_bridge"))
    checks.append(check_module("ONNX Runtime", "onnxruntime"))
    checks.append(check_module("InsightFace", "insightface"))

    print()

    try:
        import onnxruntime as ort

        print("ONNX Runtime providers:")

        for provider in ort.get_available_providers():
            print(f"  - {provider}")

    except Exception:
        pass

    print()
    print("=" * 72)

    passed = sum(checks)
    total = len(checks)

    print(f"RESULT: {passed}/{total} dependencies available")

    if passed == total:
        print("SECTION 03 ENVIRONMENT: PASS")
    else:
        print("SECTION 03 ENVIRONMENT: NOT READY")

    print("=" * 72)


if __name__ == "__main__":
    main()
