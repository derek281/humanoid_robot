import {
  CALIBRATION_COMMAND_JOINTS,
  CALIBRATION_STATE_ONLY_JOINTS,
  type CalibrationAdjustmentRequest,
  type CalibrationCanNumber,
  type CalibrationCommandJointName,
  type CalibrationContractResponse,
  type CalibrationDirection,
  type CalibrationLimitUpdateRequest,
  type CalibrationMappingUpdateRequest,
  type CalibrationMutation,
} from "./calibrationDataModel";

type Expect<T extends true> = T;

type Equal<A, B> =
  (<T>() => T extends A ? 1 : 2) extends
  (<T>() => T extends B ? 1 : 2)
    ? (
        (<T>() => T extends B ? 1 : 2) extends
        (<T>() => T extends A ? 1 : 2)
          ? true
          : false
      )
    : false;

type _CommandCount = Expect<
  Equal<
    typeof CALIBRATION_COMMAND_JOINTS["length"],
    23
  >
>;

type _StateOnlyCount = Expect<
  Equal<
    typeof CALIBRATION_STATE_ONLY_JOINTS["length"],
    2
  >
>;

type _CanContract = Expect<
  Equal<
    CalibrationCanNumber,
    0 | 1
  >
>;

type _DirectionContract = Expect<
  Equal<
    CalibrationDirection,
    -1 | 1
  >
>;

type _MutationContract = Expect<
  Equal<
    CalibrationMutation,
    | "mapping"
    | "calibrate_adjustment"
    | "calibrated_limits"
  >
>;

const mappingRequest: CalibrationMappingUpdateRequest = {
  can_number: 0,
  motor_id: 7,
};

const mappingClearRequest: CalibrationMappingUpdateRequest = {
  can_number: null,
  motor_id: null,
};

const calibrateRequest: CalibrationAdjustmentRequest = {
  raw_position_rad: 0.4,
};

const limitRequest: CalibrationLimitUpdateRequest = {
  calibrated_limit_min_rad: 0.1,
  calibrated_limit_max_rad: 1.4,
};

const limitClearRequest: CalibrationLimitUpdateRequest = {
  calibrated_limit_min_rad: null,
  calibrated_limit_max_rad: null,
};

const commandJoint: CalibrationCommandJointName =
  "left_knee_joint";

const contractGuard: Pick<
  CalibrationContractResponse,
  | "command_joint_count"
  | "authorization_policy"
  | "motor_command_enabled"
  | "trajectory_command_enabled"
  | "controller_switch_enabled"
  | "direct_can_command_enabled"
  | "joint_state_publication_enabled"
  | "calibrated_limits_may_expand_specification"
> = {
  command_joint_count: 23,
  authorization_policy: "JOINT_LIMIT_ONLY",
  motor_command_enabled: false,
  trajectory_command_enabled: false,
  controller_switch_enabled: false,
  direct_can_command_enabled: false,
  joint_state_publication_enabled: false,
  calibrated_limits_may_expand_specification: false,
};

void mappingRequest;
void mappingClearRequest;
void calibrateRequest;
void limitRequest;
void limitClearRequest;
void commandJoint;
void contractGuard;

export {};
