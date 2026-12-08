 #!/usr/bin/env python3
"""
Validate the static ASIMO v1 25-joint map.

This script checks:
- canonical joint count and ordering;
- unique indices and names;
- valid reference position ranges;
- expected actuator families;
- preservation of the supplied unlabeled reference values;
- the intentionally incomplete neck-pitch reference row.

This script does not approve:
- physical motor direction;
- encoder-zero offsets;
- mechanical hard limits;
- CAN IDs or protocols;
- direct or coupled transmissions.
"""

from pathlib import Path
from typing import Any

import yaml


CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "asimov_v1_joint_map.yaml"

EXPECTED_JOINTS = [
    "left_hip_pitch_joint",
    "left_hip_roll_joint",
    "left_hip_yaw_joint",
    "left_knee_joint",
    "left_ankle_pitch_joint",
    "left_ankle_roll_joint",
    "right_hip_pitch_joint",
    "right_hip_roll_joint",
    "right_hip_yaw_joint",
    "right_knee_joint",
    "right_ankle_pitch_joint",
    "right_ankle_roll_joint",
    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
    "left_wrist_yaw_joint",
    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",
    "right_wrist_yaw_joint",
    "waist_yaw_joint",
    "neck_yaw_joint",
    "neck_pitch_joint",
]

EXPECTED_ACTUATOR_MODELS = {
    "EC-A6416-P2-25",
    "EC-A5013-H17-100",
    "EC-A3814-H14-107",
    "EC-A4315-P2-36",
    "EC-A4310-P2-36",
}


def report_stop(message: str) -> None:
    """Print a failure without closing the user's terminal."""
    print(f"STOP: {message}")


def load_yaml(path: Path) -> dict[str, Any] | None:
    """Load YAML and report a readable problem when loading fails."""
    if not path.is_file():
        report_stop(f"Configuration file is missing: {path}")
        return None

    try:
        with path.open("r", encoding="utf-8") as file_handle:
            loaded = yaml.safe_load(file_handle)
    except (OSError, yaml.YAMLError) as error:
        report_stop(f"Could not read YAML: {error}")
        return None

    if not isinstance(loaded, dict):
        report_stop("Top-level YAML value must be a mapping.")
        return None

    return loaded


def main() -> int:
    """Run all non-destructive structural checks."""
    data = load_yaml(CONFIG_PATH)
    if data is None:
        print("Do not continue to physical calibration.")
        return 1

    problems: list[str] = []
    warnings: list[str] = []

    joint_order = data.get("joint_order")
    joints = data.get("joints")
    robot = data.get("robot")

    if not isinstance(robot, dict):
        problems.append("The robot section is missing or invalid.")
    elif robot.get("logical_joint_count") != 25:
        problems.append("robot.logical_joint_count must be 25.")

    if joint_order != EXPECTED_JOINTS:
        problems.append("joint_order does not match the canonical 25-joint order.")

    if not isinstance(joints, dict):
        problems.append("The joints section is missing or invalid.")
        joints = {}

    if set(joints.keys()) != set(EXPECTED_JOINTS):
        missing = sorted(set(EXPECTED_JOINTS) - set(joints.keys()))
        extra = sorted(set(joints.keys()) - set(EXPECTED_JOINTS), key=str)

        if missing:
            problems.append(f"Missing joints: {missing}")
        if extra:
            problems.append(f"Unknown joints: {extra}")

    observed_indices: list[int] = []

    for expected_index, joint_name in enumerate(EXPECTED_JOINTS, start=1):
        entry = joints.get(joint_name)

        if not isinstance(entry, dict):
            problems.append(f"{joint_name}: entry is missing or invalid.")
            continue

        index = entry.get("index")
        if type(index) is int:
            observed_indices.append(index)

        if type(index) is not int or index != expected_index:
            problems.append(
                f"{joint_name}: index {index!r} should be {expected_index}."
            )

        actuator_model = entry.get("actuator_model")
        if not isinstance(actuator_model, str) or actuator_model not in EXPECTED_ACTUATOR_MODELS:
            problems.append(
                f"{joint_name}: unsupported actuator model {actuator_model!r}."
            )

        minimum = entry.get("reference_position_min_rad")
        maximum = entry.get("reference_position_max_rad")

        if not isinstance(minimum, (int, float)):
            problems.append(f"{joint_name}: invalid minimum reference limit.")
        if not isinstance(maximum, (int, float)):
            problems.append(f"{joint_name}: invalid maximum reference limit.")

        if isinstance(minimum, (int, float)) and isinstance(maximum, (int, float)):
            if minimum >= maximum:
                problems.append(
                    f"{joint_name}: minimum limit must be smaller than maximum."
                )

        raw_values = entry.get("unlabeled_reference_values")

        if not isinstance(raw_values, list):
            problems.append(
                f"{joint_name}: unlabeled_reference_values must be a list."
            )
            continue

        if joint_name == "neck_pitch_joint":
            if len(raw_values) != 6:
                problems.append(
                    "neck_pitch_joint must preserve exactly six supplied trailing values."
                )

            if entry.get("reference_row_incomplete") is not True:
                problems.append(
                    "neck_pitch_joint must be marked reference_row_incomplete: true."
                )
        elif len(raw_values) != 7:
            problems.append(
                f"{joint_name}: expected seven supplied trailing values, "
                f"found {len(raw_values)}."
            )

    if sorted(observed_indices) != list(range(1, 26)):
        problems.append("Joint indices must contain each integer from 1 through 25.")

    defaults = data.get("physical_calibration_defaults")
    if not isinstance(defaults, dict):
        problems.append("physical_calibration_defaults is missing or invalid.")
    else:
        if defaults.get("direction_sign") != 0:
            problems.append(
                "Initial direction_sign must remain 0 until bench calibration."
            )

        if defaults.get("physical_enable_allowed") is not False:
            problems.append(
                "physical_enable_allowed must remain false at this stage."
            )

        if defaults.get("protocol_verified") is not False:
            problems.append(
                "protocol_verified must remain false at this stage."
            )

    if problems:
        print("ASIMO v1 joint-map structural audit: FAILED")
        for problem in problems:
            print(f"  - {problem}")

        print()
        print("STOP: Correct the map before continuing.")
        print("No physical motor should be enabled.")
        return 1

    warnings.append(
        "Motor directions, zero offsets, transmission mappings, CAN IDs, "
        "protocols, and physical limits are still unverified."
    )
    warnings.append(
        "The trailing numeric columns are preserved but remain unnamed."
    )
    warnings.append(
        "The neck_pitch_joint source row contains only six trailing values."
    )

    print("ASIMO v1 joint-map structural audit: PASS")
    print("Canonical joint count: 25")
    print("Canonical ordering: PASS")
    print("Reference position ranges: PASS")
    print("Actuator-family names: PASS")
    print("Physical motor enable: BLOCKED")

    print()
    for warning in warnings:
        print(f"WARNING: {warning}")

    print()
    print(
        "Do not continue to powered motor motion until physical calibration "
        "has been completed joint by joint."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
