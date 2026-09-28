/**
 * Layer 09-10.17 — Dashboard Calibration Data Model.
 *
 * This file describes the simplified calibration contract only.
 *
 * It deliberately contains no legacy calibration session/wizard state,
 * no motor command path, no ROS publisher, and no controller ownership.
 */

export const CALIBRATION_COMMAND_JOINTS = [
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
] as const;

export type CalibrationCommandJointName =
  (typeof CALIBRATION_COMMAND_JOINTS)[number];

export const CALIBRATION_STATE_ONLY_JOINTS = [
  "left_wrist_yaw_joint",
  "right_wrist_yaw_joint",
] as const;

export type CalibrationStateOnlyJointName =
  (typeof CALIBRATION_STATE_ONLY_JOINTS)[number];

export type CalibrationCanNumber = 0 | 1;
export type CalibrationDirection = -1 | 1;

export type CalibrationMutation =
  | "mapping"
  | "calibrate_adjustment"
  | "calibrated_limits";

export type CalibrationAuthorizationPolicy =
  "JOINT_LIMIT_ONLY";

export interface CalibrationContractResponse {
  command_joint_count: 23;
  mutation_enabled: true;
  enabled_mutations: CalibrationMutation[];

  mapping_edit_enabled: true;
  mapping_edit_endpoint:
    "/api/calibration/joints/{joint_name}/mapping";

  calibrate_adjustment_enabled: true;
  calibrate_adjustment_endpoint:
    "/api/calibration/joints/{joint_name}/calibrate";

  calibrated_limit_edit_enabled: true;
  calibrated_limit_edit_endpoint:
    "/api/calibration/joints/{joint_name}/limits";

  calibrated_limits_may_expand_specification: false;
  generic_record_mutation_enabled: false;

  motor_command_enabled: false;
  trajectory_command_enabled: false;
  controller_switch_enabled: false;
  direct_can_command_enabled: false;
  joint_state_publication_enabled: false;

  authorization_policy: CalibrationAuthorizationPolicy;

  [key: string]: unknown;
}

export interface CalibrationJointRecord {
  index: number;
  joint_name: CalibrationCommandJointName;

  can_number: CalibrationCanNumber | null;
  motor_id: number | null;

  direction: CalibrationDirection;
  initial_position_rad?: number | null;
  adjust_rad: number;

  calibrated_limit_min_rad: number | null;
  calibrated_limit_max_rad: number | null;

  calibrated: boolean;

  original_min_rad: number;
  original_max_rad: number;

  effective_min_rad: number;
  effective_max_rad: number;

  [key: string]: unknown;
}

export interface CalibrationTableResponse {
  joint_count: 23;
  mapped_count: number;
  calibrated_count: number;
  calibrated_limit_count: number;
  joints: CalibrationJointRecord[];

  [key: string]: unknown;
}

export type CalibrationJointResponse =
  CalibrationJointRecord;

export interface CalibrationFileJointRecord {
  can_number: CalibrationCanNumber | null;
  motor_id: number | null;
  direction: CalibrationDirection;
  adjust_rad: number;
  calibrated_limit_min_rad: number | null;
  calibrated_limit_max_rad: number | null;
  calibrated: boolean;
}

export interface CalibrationFileDocument {
  schema_version: 1;
  joints: Record<
    CalibrationCommandJointName,
    CalibrationFileJointRecord
  >;
}

export interface CalibrationValidationRequest
  extends CalibrationFileDocument {}

export interface CalibrationValidationResponse {
  valid: boolean;
  saved: false;
  errors?: string[];
  [key: string]: unknown;
}

export interface CalibrationMappingUpdateRequest {
  can_number: CalibrationCanNumber | null;
  motor_id: number | null;
}

export interface CalibrationMappingUpdateResponse {
  updated: boolean;
  saved: true;
  joint_name: CalibrationCommandJointName;
  can_number: CalibrationCanNumber | null;
  motor_id: number | null;
  mapping_state: "MAPPED" | "UNMAPPED";
}

export interface CalibrationAdjustmentRequest {
  /**
   * Raw decoded ENCOS motor position.
   *
   * This is not /joint_states position and is not the calibrated position.
   */
  raw_position_rad: number;
}

export interface CalibrationAdjustmentResponse {
  saved: true;
  calibrated: true;
  joint_name: CalibrationCommandJointName;

  can_number: CalibrationCanNumber;
  motor_id: number;
  direction: CalibrationDirection;

  raw_position_rad: number;
  initial_position_rad: number;
  initial_pose_name: string;
  adjust_rad: number;

  formula:
    "adjust_rad = q_initial - direction * q_raw";

  motor_motion_requested: false;
  can_set_zero_requested: false;
  trajectory_requested: false;
}

export interface CalibrationLimitUpdateRequest {
  calibrated_limit_min_rad: number | null;
  calibrated_limit_max_rad: number | null;
}

export interface CalibrationLimitUpdateResponse {
  saved: true;
  joint_name: CalibrationCommandJointName;

  calibrated_limits_configured: boolean;

  original_min_rad: number;
  original_max_rad: number;

  calibrated_limit_min_rad: number | null;
  calibrated_limit_max_rad: number | null;

  effective_min_rad: number;
  effective_max_rad: number;

  specification_expansion_allowed: false;
}

/**
 * Live decoded ENCOS telemetry model for later dashboard layers.
 *
 * Layer 09-10.17 defines the shape only. It does not claim that a
 * frontend HTTP endpoint for this data is already implemented.
 */
export interface CalibrationLiveEncosTelemetry {
  joint_name: CalibrationCommandJointName;

  can_number: CalibrationCanNumber | null;
  motor_id: number | null;

  raw_position_rad: number | null;
  raw_velocity_rad_s: number | null;

  raw_current_a: number | null;
  joint_current_a: number | null;

  estimated_torque_nm: number | null;

  motor_temperature_c: number | null;
  mos_temperature_c: number | null;

  sample_age_sec: number | null;
  connected: boolean | null;
}

export interface DashboardCalibrationJointModel {
  calibration: CalibrationJointRecord;
  live: CalibrationLiveEncosTelemetry | null;
}

export interface DashboardCalibrationModel {
  contract: CalibrationContractResponse;
  table: CalibrationTableResponse;
  joints: DashboardCalibrationJointModel[];
}

const COMMAND_JOINT_SET = new Set<string>(
  CALIBRATION_COMMAND_JOINTS,
);

const STATE_ONLY_JOINT_SET = new Set<string>(
  CALIBRATION_STATE_ONLY_JOINTS,
);

export function isCalibrationCommandJointName(
  value: string,
): value is CalibrationCommandJointName {
  return COMMAND_JOINT_SET.has(value);
}

export function isCalibrationStateOnlyJointName(
  value: string,
): value is CalibrationStateOnlyJointName {
  return STATE_ONLY_JOINT_SET.has(value);
}

export function calibrationJointIndex(
  jointName: CalibrationCommandJointName,
): number {
  return CALIBRATION_COMMAND_JOINTS.indexOf(jointName);
}

export function hasCompleteCanMapping(
  row: Pick<
    CalibrationJointRecord,
    "can_number" | "motor_id"
  >,
): boolean {
  return (
    row.can_number !== null
    && row.motor_id !== null
  );
}

export function hasCalibratedLimits(
  row: Pick<
    CalibrationJointRecord,
    | "calibrated_limit_min_rad"
    | "calibrated_limit_max_rad"
  >,
): boolean {
  return (
    row.calibrated_limit_min_rad !== null
    && row.calibrated_limit_max_rad !== null
  );
}

export function isInsideOriginalSpecification(
  row: Pick<
    CalibrationJointRecord,
    | "original_min_rad"
    | "original_max_rad"
    | "effective_min_rad"
    | "effective_max_rad"
  >,
): boolean {
  return (
    row.effective_min_rad >= row.original_min_rad
    && row.effective_max_rad <= row.original_max_rad
    && row.effective_min_rad < row.effective_max_rad
  );
}

export function assertCalibrationTableContract(
  table: CalibrationTableResponse,
): void {
  if (table.joint_count !== 23) {
    throw new Error(
      `Calibration table joint_count=${table.joint_count}; expected 23`,
    );
  }

  if (table.joints.length !== 23) {
    throw new Error(
      `Calibration table rows=${table.joints.length}; expected 23`,
    );
  }

  const names = table.joints.map(
    (row) => row.joint_name,
  );

  for (
    let index = 0;
    index < CALIBRATION_COMMAND_JOINTS.length;
    index += 1
  ) {
    const expected =
      CALIBRATION_COMMAND_JOINTS[index];

    const actual =
      names[index];

    if (actual !== expected) {
      throw new Error(
        `Calibration joint order mismatch at ${index}: `
        + `actual=${String(actual)} expected=${expected}`,
      );
    }
  }

  for (const stateOnly of CALIBRATION_STATE_ONLY_JOINTS) {
    if (names.includes(
      stateOnly as CalibrationCommandJointName,
    )) {
      throw new Error(
        `State-only joint leaked into calibration table: ${stateOnly}`,
      );
    }
  }

  for (const row of table.joints) {
    if (!isInsideOriginalSpecification(row)) {
      throw new Error(
        `Effective limit outside original specification: ${row.joint_name}`,
      );
    }
  }
}
