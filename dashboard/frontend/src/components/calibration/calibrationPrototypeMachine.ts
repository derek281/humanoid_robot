import {
  COMMAND_JOINTS,
  GROUP_LABELS,
  STEP_TITLES,
  type CalibrationGroup,
  type JointDefinition,
} from "./calibrationWorkflowContract";


export {
  COMMAND_JOINTS,
  GROUP_LABELS,
  STEP_TITLES,
};


export type {
  CalibrationGroup,
  JointDefinition,
};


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
  if (
    index
    ===
    0
  ) {
    return true;
  }

  return completedStepFlags(
    state,
  )
    .slice(
      0,
      index,
    )
    .every(Boolean);
}


export function verifiedJointCount(
  states:
    Record<
      string,
      JointCalibrationState
    >,
): number {
  return Object.values(
    states,
  )
    .filter(
      state =>
        state.verified,
    )
    .length;
}


export function isRobotCalibrationComplete(
  states:
    Record<
      string,
      JointCalibrationState
    >,
): boolean {
  return (
    verifiedJointCount(
      states,
    )
    ===
    COMMAND_JOINTS.length
  );
}


export function stateProgressPercent(
  state: JointCalibrationState,
): number {
  const completed =
    completedStepFlags(
      state,
    )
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
    state.limits.mechanicalMinRad
    !==
    null
    &&
    state.limits.mechanicalMaxRad
    !==
    null
    &&
    state.limits.mechanicalMinRad
    >=
    state.limits.mechanicalMaxRad
  ) {
    return (
      "Mechanical minimum must be less than mechanical maximum."
    );
  }

  if (
    state.verified
    &&
    !state.validation.passed
  ) {
    return (
      "A joint cannot be verified before validation passes."
    );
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
    return (
      "Validation cannot pass before all calibration measurements are verified."
    );
  }

  return null;
}
