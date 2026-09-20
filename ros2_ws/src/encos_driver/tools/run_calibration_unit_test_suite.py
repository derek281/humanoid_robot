#!/usr/bin/env python3

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import yaml

ROOT = Path(__file__).resolve().parents[1]

# ROS workspace root. Some legacy calibration tests use
# workspace-relative paths such as src/encos_driver/...
WORKSPACE = ROOT.parents[1]
TEST = ROOT / "test"
INCLUDE = ROOT / "include"
CFG = ROOT / "config" / "calibration_unit_test_suite.yaml"
OUT = Path("/tmp/humanoid_layer09_10_37/unit_test_summary.json")

CPP_PATTERNS = (
    "test_calibration*.cpp",
    "test_virtual*.cpp",
    "test_motor_mapping*.cpp",
    "test_direction_calibration*.cpp",
    "test_mechanical_zero*.cpp",
    "test_minimum_joint_limit*.cpp",
    "test_maximum_joint_limit*.cpp",
    "test_operating_joint_limit*.cpp",
    "test_selected_joint*.cpp",
    "test_bumpless*.cpp",
    "test_full_23_joint*.cpp",
)

ROS_PREFIXES = (
    "rclcpp/",
    "rclcpp_action/",
    "sensor_msgs/",
    "std_msgs/",
    "trajectory_msgs/",
    "control_msgs/",
    "hardware_interface/",
    "controller_interface/",
    "pluginlib/",
    "ament_index_cpp/",
)


def run(cmd, timeout=180):
    p = subprocess.run(
        cmd,
        cwd=str(WORKSPACE),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=timeout,
        check=False,
    )
    return p.returncode, p.stdout


def cpp_files():
    found = {}
    for pat in CPP_PATTERNS:
        for path in TEST.glob(pat):
            found[str(path.resolve())] = path
    return sorted(found.values(), key=lambda p: p.name)


def ros_dependent(path):
    text = path.read_text(encoding="utf-8", errors="replace")
    includes = re.findall(
        r'^\s*#\s*include\s*[<"]([^>"]+)[>"]',
        text,
        flags=re.MULTILINE,
    )
    return any(
        inc.startswith(ROS_PREFIXES)
        for inc in includes
    )


def check_contract(cfg, failures):
    def ck(cond, msg):
        print(("PASS: " if cond else "FAIL: ") + msg)
        if not cond:
            failures.append("contract:" + msg)

    ck(cfg.get("schema_version") == 1, "schema_version == 1")
    ck(cfg.get("layer") == "09-10.37", "layer = 09-10.37")
    ck(cfg.get("mode") == "software_only", "mode = software_only")

    joint = cfg.get("joint_contract", {})
    ck(joint.get("command_joint_count") == 23, "command_joint_count = 23")
    ck(joint.get("state_joint_count") == 25, "state_joint_count = 25")
    ck(
        set(joint.get("state_only_joints", []))
        == {"left_wrist_yaw_joint", "right_wrist_yaw_joint"},
        "state-only wrists exact",
    )

    auth = cfg.get("authorization_policy", {})
    ck(auth.get("policy") == "JOINT_LIMIT_ONLY", "authorization = JOINT_LIMIT_ONLY")
    ck(
        auth.get("only_authorization_input") == ["joint_limit_ok"],
        "joint_limit_ok only authorization input",
    )
    for key in (
        "calibration_test_result_used_as_authorization_input",
        "calibration_validity_used_as_authorization_input",
        "estop_used_as_software_authorization",
        "fall_used_as_software_authorization",
        "thermal_used_as_software_authorization",
    ):
        ck(auth.get(key) is False, key + "=false")

    control = cfg.get("control_policy", {})
    for key in (
        "direct_motor_command",
        "direct_encos_command",
        "actuator_enable",
        "direct_joint_trajectory_publish",
        "live_public_action_goal_sent",
        "live_internal_jtc_goal_sent",
        "modify_ros2_control_system_interface",
    ):
        ck(control.get(key) is False, key + "=false")

    ck(cfg.get("next_layer") == "09-10.38", "next_layer = 09-10.38")


def main():
    cfg = yaml.safe_load(CFG.read_text(encoding="utf-8"))
    OUT.parent.mkdir(parents=True, exist_ok=True)

    failures = []
    result = {
        "schema_version": 1,
        "layer": "09-10.37",
        "python": [],
        "cpp": [],
        "ros_dependent_cpp": [],
        "counts": {},
        "failures": [],
        "pass": False,
    }

    print("============================================================")
    print(" LAYER 09-10.37 — CONSOLIDATED UNIT TEST RUNNER")
    print("============================================================")
    print()
    print("===== CONTRACT =====")
    check_contract(cfg, failures)

    print()
    print("===== REQUIRED PYTHON TESTS =====")

    py_passed = 0
    required_py = cfg.get("required_python_tests", [])

    for name in required_py:
        path = TEST / name
        item = {"name": name, "return_code": None, "pass": False}

        if not path.is_file():
            print("FAIL: missing", name)
            failures.append("missing_python:" + name)
            result["python"].append(item)
            continue

        rc, output = run([sys.executable, str(path)])
        print(output, end="" if output.endswith("\n") else "\n")
        item["return_code"] = rc
        item["pass"] = rc == 0

        if rc == 0:
            py_passed += 1
            print("PASS:", name)
        else:
            failures.append("python:" + name)
            print("FAIL:", name, "RC=", rc)

        result["python"].append(item)

    print()
    print("===== PURE C++ TEST DISCOVERY / EXECUTION =====")

    pure_passed = 0
    pure_failed = 0
    ros_count = 0

    build_root = Path(
        tempfile.mkdtemp(prefix="cpp_", dir=str(OUT.parent))
    )

    try:
        files = cpp_files()
        print("CPP_DISCOVERED=", len(files), sep="")

        for i, path in enumerate(files):
            if ros_dependent(path):
                ros_count += 1
                result["ros_dependent_cpp"].append(path.name)
                print("COLCON-COVERED:", path.name)
                continue

            binary = build_root / f"{i:03d}_{path.stem}"
            cmd = [
                "g++",
                "-std=c++17",
                "-O0",
                "-g",
                "-Wall",
                "-Wextra",
                "-Wpedantic",
                "-I",
                str(INCLUDE),
                str(path),
                "-o",
                str(binary),
            ]

            crc, cout = run(cmd)

            item = {
                "name": path.name,
                "compile_return_code": crc,
                "run_return_code": None,
                "pass": False,
            }

            if crc != 0:
                pure_failed += 1
                failures.append("cpp_compile:" + path.name)
                print("FAIL: compile", path.name)
                print(cout, end="" if cout.endswith("\n") else "\n")
                result["cpp"].append(item)
                continue

            if cout.strip():
                print(cout, end="" if cout.endswith("\n") else "\n")

            rrc, rout = run([str(binary)])
            print(rout, end="" if rout.endswith("\n") else "\n")

            item["run_return_code"] = rrc
            item["pass"] = rrc == 0

            if rrc == 0:
                pure_passed += 1
                print("PASS:", path.name)
            else:
                pure_failed += 1
                failures.append("cpp_run:" + path.name)
                print("FAIL:", path.name, "RC=", rrc)

            result["cpp"].append(item)

    finally:
        shutil.rmtree(build_root, ignore_errors=True)

    min_cpp = int(
        cfg.get("cpp_discovery", {}).get("minimum_pure_cpp_passed", 12)
    )

    min_py = int(
        cfg.get("acceptance", {}).get("required_python_passed", 4)
    )

    if py_passed < min_py:
        failures.append("python_minimum")

    if pure_passed < min_cpp:
        failures.append("cpp_minimum")

    if pure_failed != 0:
        failures.append("cpp_zero_failure_gate")

    result["counts"] = {
        "python_required": len(required_py),
        "python_passed": py_passed,
        "pure_cpp_passed": pure_passed,
        "pure_cpp_failed": pure_failed,
        "ros_dependent_cpp": ros_count,
        "minimum_python": min_py,
        "minimum_pure_cpp": min_cpp,
    }

    result["failures"] = sorted(set(failures))
    result["pass"] = len(result["failures"]) == 0

    OUT.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    print()
    print("===== COUNTS =====")
    for key, value in result["counts"].items():
        print(f"{key.upper()}={value}")

    print("SUMMARY_JSON=", OUT, sep="")

    print()
    print("============================================================")
    if result["pass"]:
        print(" LAYER 09-10.37 PURE UNIT TEST SUITE: PASS")
        print("============================================================")
        return 0

    print(" LAYER 09-10.37 PURE UNIT TEST SUITE: FAIL")
    print("============================================================")
    print("FAILURES=" + ",".join(result["failures"]))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
