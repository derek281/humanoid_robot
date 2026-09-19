export type CalibrationPhase =
  | "NOT_STARTED"
  | "MOTOR_MAPPING"
  | "DIRECTION"
  | "ZERO"
  | "MIN_LIMIT"
  | "MAX_LIMIT"
  | "VALIDATION"
  | "READY_TO_VERIFY"
  | "VERIFIED"
  | "ERROR";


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


export type JointCalibrationState = {
  jointName: string;
  phase: CalibrationPhase;

  motorMapping: {
    canInterface: "can0" | "can1" | null;
    motorId: number | null;
    verified: boolean;
  };

  direction: {
    observedDeltaRad: number | null;
    sign: -1 | 1 | null;
    verified: boolean;
  };

  zero: {
    rawPositionRad: number | null;
    offsetRad: number | null;
    verified: boolean;
  };

  limits: {
    mechanicalMinRad: number | null;
    mechanicalMaxRad: number | null;
    operatingMinRad: number | null;
    operatingMaxRad: number | null;
    minVerified: boolean;
    maxVerified: boolean;
  };

  validation: {
    passed: boolean;
    maxErrorRad: number | null;
  };

  verified: boolean;

  error: string | null;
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


export const STEP_TITLES = [
  "Motor Mapping",
  "Direction",
  "Mechanical Zero",
  "Minimum Limit",
  "Maximum Limit",
  "Validation",
  "Verification",
] as const;


export function createJointCalibrationState(
  jointName: string,
): JointCalibrationState {
  return {
    jointName,
    phase: "NOT_STARTED",

    motorMapping: {
      canInterface: null,
      motorId: null,
      verified: false,
    },

    direction: {
      observedDeltaRad: null,
      sign: null,
      verified: false,
    },

    zero: {
      rawPositionRad: null,
      offsetRad: null,
      verified: false,
    },

    limits: {
      mechanicalMinRad: null,
      mechanicalMaxRad: null,
      operatingMinRad: null,
      operatingMaxRad: null,
      minVerified: false,
      maxVerified: false,
    },

    validation: {
      passed: false,
      maxErrorRad: null,
    },

    verified: false,
    error: null,
  };
}


export function createAllCalibrationStates():
  Record<string, JointCalibrationState> {

  return Object.fromEntries(
    COMMAND_JOINTS.map(
      joint => [
        joint.name,
        createJointCalibrationState(joint.name),
      ],
    ),
  );
}


export function phaseStepIndex(
  phase: CalibrationPhase,
): number {
  switch (phase) {
    case "NOT_STARTED":
    case "MOTOR_MAPPING":
      return 0;

    case "DIRECTION":
      return 1;

    case "ZERO":
      return 2;

    case "MIN_LIMIT":
      return 3;

    case "MAX_LIMIT":
      return 4;

    case "VALIDATION":
      return 5;

    case "READY_TO_VERIFY":
    case "VERIFIED":
      return 6;

    case "ERROR":
      return 0;
  }
}


export function completedStepFlags(
  state: JointCalibrationState,
): boolean[] {
  return [
    state.motorMapping.verified,
    state.direction.verified,
    state.zero.verified,
    state.limits.minVerified,
    state.limits.maxVerified,
    state.validation.passed,
    state.verified,
  ];
}


export function canOpenStep(
  state: JointCalibrationState,
  index: number,
): boolean {
  if (index === 0) {
    return true;
  }

  return completedStepFlags(state)
    .slice(0, index)
    .every(Boolean);
}


export function verifiedJointCount(
  states: Record<string, JointCalibrationState>,
): number {
  return Object.values(states)
    .filter(
      state =>
        state.verified,
    )
    .length;
}


export function stateProgressPercent(
  state: JointCalibrationState,
): number {
  const completed =
    completedStepFlags(state)
      .filter(Boolean)
      .length;

  return (
    completed
    /
    STEP_TITLES.length
  )
  *
  100;
}


export function validateStateInvariant(
  state: JointCalibrationState,
): string | null {
  if (
    state.limits.mechanicalMinRad !== null
    &&
    state.limits.mechanicalMaxRad !== null
    &&
    state.limits.mechanicalMinRad
    >=
    state.limits.mechanicalMaxRad
  ) {
    return "Mechanical minimum must be less than mechanical maximum.";
  }

  if (
    state.verified
    &&
    !state.validation.passed
  ) {
    return "A joint cannot be verified before validation passes.";
  }

  if (
    state.validation.passed
    &&
    (
      !state.motorMapping.verified
      ||
      !state.direction.verified
      ||
      !state.zero.verified
      ||
      !state.limits.minVerified
      ||
      !state.limits.maxVerified
    )
  ) {
    return "Validation cannot pass before all calibration measurements are verified.";
  }

  return null;
}
