export const CALIBRATION_CONTRACT_VERSION =
  "layer09-08.06-v1" as const;


export const REQUIRED_COMMAND_JOINT_COUNT =
  23 as const;


export const STATE_ONLY_JOINTS = [
  "left_wrist_yaw_joint",
  "right_wrist_yaw_joint",
] as const;


export type CalibrationGroup =
  | "left_leg"
  | "right_leg"
  | "left_arm"
  | "right_arm"
  | "neck"
  | "waist";


export type JointDefinition = {
  name: string;
  label: string;
  group: CalibrationGroup;
};


export const COMMAND_JOINTS: JointDefinition[] = [
  { name: "left_hip_pitch_joint", label: "Left Hip Pitch", group: "left_leg" },
  { name: "left_hip_roll_joint", label: "Left Hip Roll", group: "left_leg" },
  { name: "left_hip_yaw_joint", label: "Left Hip Yaw", group: "left_leg" },
  { name: "left_knee_joint", label: "Left Knee", group: "left_leg" },
  { name: "left_ankle_pitch_joint", label: "Left Ankle Pitch", group: "left_leg" },
  { name: "left_ankle_roll_joint", label: "Left Ankle Roll", group: "left_leg" },

  { name: "right_hip_pitch_joint", label: "Right Hip Pitch", group: "right_leg" },
  { name: "right_hip_roll_joint", label: "Right Hip Roll", group: "right_leg" },
  { name: "right_hip_yaw_joint", label: "Right Hip Yaw", group: "right_leg" },
  { name: "right_knee_joint", label: "Right Knee", group: "right_leg" },
  { name: "right_ankle_pitch_joint", label: "Right Ankle Pitch", group: "right_leg" },
  { name: "right_ankle_roll_joint", label: "Right Ankle Roll", group: "right_leg" },

  { name: "waist_yaw_joint", label: "Waist Yaw", group: "waist" },

  { name: "neck_yaw_joint", label: "Neck Yaw", group: "neck" },
  { name: "neck_pitch_joint", label: "Neck Pitch", group: "neck" },

  { name: "right_shoulder_pitch_joint", label: "Right Shoulder Pitch", group: "right_arm" },
  { name: "right_shoulder_roll_joint", label: "Right Shoulder Roll", group: "right_arm" },
  { name: "right_shoulder_yaw_joint", label: "Right Shoulder Yaw", group: "right_arm" },
  { name: "right_elbow_joint", label: "Right Elbow", group: "right_arm" },

  { name: "left_shoulder_pitch_joint", label: "Left Shoulder Pitch", group: "left_arm" },
  { name: "left_shoulder_roll_joint", label: "Left Shoulder Roll", group: "left_arm" },
  { name: "left_shoulder_yaw_joint", label: "Left Shoulder Yaw", group: "left_arm" },
  { name: "left_elbow_joint", label: "Left Elbow", group: "left_arm" },
];


export const GROUP_LABELS: Array<{
  key: CalibrationGroup;
  label: string;
}> = [
  { key: "left_leg", label: "LEFT LEG" },
  { key: "right_leg", label: "RIGHT LEG" },
  { key: "left_arm", label: "LEFT ARM" },
  { key: "right_arm", label: "RIGHT ARM" },
  { key: "neck", label: "NECK" },
  { key: "waist", label: "WAIST" },
];


export const EXPECTED_GROUP_COUNTS = {
  left_leg: 6,
  right_leg: 6,
  left_arm: 4,
  right_arm: 4,
  neck: 2,
  waist: 1,
} as const;


export const STEP_TITLES = [
  "Motor Mapping",
  "Direction",
  "Mechanical Zero",
  "Minimum Limit",
  "Maximum Limit",
  "Validation",
  "Verification",
] as const;


export const CALIBRATION_EQUATIONS = {
  rosFromMotor:
    "q_ROS = s_i * q_motor + b_i",

  zeroOffsetAtReference:
    "b_i = q_ref - s_i * q_motor_ref",

  motorFromRos:
    "q_motor_cmd = s_i * (q_ROS_cmd - b_i)",
} as const;


export const CALIBRATION_RULES = {
  unknownValuePolicy:
    "Unknown calibration values remain null and display as UNKNOWN or —.",

  sequentialWorkflow:
    "Calibration steps unlock only after all prerequisite steps are complete.",

  captureIsNotVerification:
    "Capturing or saving a value does not verify a joint.",

  validationIsNotVerification:
    "Validation passing does not automatically verify a joint.",

  explicitVerification:
    "Joint verification requires an explicit operator VERIFY JOINT action.",

  robotCompletion:
    "Robot calibration is complete only when all 23 command joints are verified.",

  stateOnlyWrists:
    "Wrist yaw joints are state-only and are never calibration command targets.",

  noPhysicalOutput:
    "Layer 09-08 Dashboard workflow produces no physical motor output.",

  anklePhysicalMapping:
    "Physical ankle A/B-to-pitch/roll mapping is not frozen by this UI contract and must be verified during hardware commissioning.",
} as const;


export function assertFrozenCalibrationContract(): void {
  if (
    COMMAND_JOINTS.length
    !==
    REQUIRED_COMMAND_JOINT_COUNT
  ) {
    throw new Error(
      `Calibration contract requires ${REQUIRED_COMMAND_JOINT_COUNT} command joints; found ${COMMAND_JOINTS.length}.`,
    );
  }

  const names =
    COMMAND_JOINTS.map(
      joint =>
        joint.name,
    );

  if (
    new Set(names).size
    !==
    names.length
  ) {
    throw new Error(
      "Calibration contract contains duplicate command joint names.",
    );
  }

  for (
    const stateOnly
    of
    STATE_ONLY_JOINTS
  ) {
    if (
      names.includes(
        stateOnly,
      )
    ) {
      throw new Error(
        `State-only joint ${stateOnly} must not appear in COMMAND_JOINTS.`,
      );
    }
  }

  if (
    STEP_TITLES.length
    !==
    7
  ) {
    throw new Error(
      "Calibration contract requires exactly seven workflow steps.",
    );
  }

  for (
    const [
      group,
      expected,
    ]
    of
    Object.entries(
      EXPECTED_GROUP_COUNTS,
    )
  ) {
    const actual =
      COMMAND_JOINTS.filter(
        joint =>
          joint.group
          ===
          group,
      )
        .length;

    if (
      actual
      !==
      expected
    ) {
      throw new Error(
        `Calibration group ${group} requires ${expected} joints; found ${actual}.`,
      );
    }
  }
}


assertFrozenCalibrationContract();
