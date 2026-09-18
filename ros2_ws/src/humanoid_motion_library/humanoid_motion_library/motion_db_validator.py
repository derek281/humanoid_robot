import json
import math


COMMAND_JOINTS = [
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

    "waist_yaw_joint",

    "neck_yaw_joint",
    "neck_pitch_joint",

    "right_shoulder_pitch_joint",
    "right_shoulder_roll_joint",
    "right_shoulder_yaw_joint",
    "right_elbow_joint",

    "left_shoulder_pitch_joint",
    "left_shoulder_roll_joint",
    "left_shoulder_yaw_joint",
    "left_elbow_joint",
]


def validate_pose_record(
    *,
    pose_name,
    joint_names_json,
    positions_json,
    transition_duration_sec,
):
    try:
        joint_names = json.loads(joint_names_json)
    except Exception as exc:
        raise ValueError(
            f"pose {pose_name!r}: invalid joint_names_json: {exc}"
        ) from exc

    try:
        positions = json.loads(positions_json)
    except Exception as exc:
        raise ValueError(
            f"pose {pose_name!r}: invalid positions_json: {exc}"
        ) from exc

    if not isinstance(joint_names, list):
        raise ValueError(
            f"pose {pose_name!r}: joint_names_json is not a list"
        )

    if not isinstance(positions, list):
        raise ValueError(
            f"pose {pose_name!r}: positions_json is not a list"
        )

    if len(joint_names) != 23:
        raise ValueError(
            f"pose {pose_name!r}: expected 23 joint names, "
            f"got {len(joint_names)}"
        )

    if len(positions) != 23:
        raise ValueError(
            f"pose {pose_name!r}: expected 23 positions, "
            f"got {len(positions)}"
        )

    if joint_names != COMMAND_JOINTS:
        raise ValueError(
            f"pose {pose_name!r}: joint order does not match "
            "canonical 23-joint command contract"
        )

    if len(set(joint_names)) != 23:
        raise ValueError(
            f"pose {pose_name!r}: duplicate joint names detected"
        )

    validated_positions = []

    for index, value in enumerate(positions):
        try:
            value = float(value)
        except Exception as exc:
            raise ValueError(
                f"pose {pose_name!r}: position[{index}] "
                f"is not numeric: {value!r}"
            ) from exc

        if not math.isfinite(value):
            raise ValueError(
                f"pose {pose_name!r}: position[{index}] "
                f"is non-finite: {value!r}"
            )

        validated_positions.append(value)

    try:
        duration = float(transition_duration_sec)
    except Exception as exc:
        raise ValueError(
            f"pose {pose_name!r}: invalid transition duration"
        ) from exc

    if not math.isfinite(duration):
        raise ValueError(
            f"pose {pose_name!r}: transition duration is non-finite"
        )

    if duration <= 0.0:
        raise ValueError(
            f"pose {pose_name!r}: transition duration must be > 0"
        )

    return joint_names, validated_positions
