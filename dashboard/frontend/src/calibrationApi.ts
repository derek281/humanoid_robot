export type CalibrationApiResponse = {
  ok?: boolean;
  action?: string;
  response?: Record<string, unknown>;
  [key: string]: unknown;
};

export type StartCalibrationSessionRequest = {
  requested_mode: 'VIRTUAL' | 'HARDWARE';
  requested_joint?: string;
};

export type EndCalibrationSessionRequest = {
  session_id: string;
  save_before_close?: boolean;
};

export type ApplyCalibrationStepRequest = {
  session_id: string;
  operation:
    | 'MAP'
    | 'CALIBRATE_DIRECTION'
    | 'CALIBRATE_ZERO'
    | 'CAPTURE_MINIMUM_LIMIT'
    | 'CAPTURE_MAXIMUM_LIMIT'
    | 'GENERATE_OPERATING_LIMITS'
    | 'VALIDATE';
  joint_name: string;

  bus_name_known?: boolean;
  bus_name?: string;

  motor_id_known?: boolean;
  motor_id?: number;

  ros_reference_deltas?: number[];
  motor_position_deltas?: number[];

  measured_motor_position_known?: boolean;
  measured_motor_position_rad?: number;

  desired_ros_reference_known?: boolean;
  desired_ros_reference_rad?: number;

  lower_margin_known?: boolean;
  lower_margin_rad?: number;

  upper_margin_known?: boolean;
  upper_margin_rad?: number;
};

const BASE = '/api/calibration';

async function requestJson<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(
    `${BASE}${path}`,
    {
      ...init,
      headers: {
        'Content-Type': 'application/json',
        ...(init?.headers ?? {}),
      },
    },
  );

  const payload = await response.json();

  if (!response.ok) {
    throw new Error(
      JSON.stringify(payload),
    );
  }

  return payload as T;
}

function post<T>(
  path: string,
  payload: unknown,
): Promise<T> {
  return requestJson<T>(
    path,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    },
  );
}

export const calibrationApi = {
  bridgeStatus: () =>
    requestJson<CalibrationApiResponse>(
      '/bridge/status',
    ),

  status: () =>
    requestJson<CalibrationApiResponse>(
      '/runtime/status',
    ),

  database: () =>
    requestJson<CalibrationApiResponse>(
      '/database',
    ),

  jointRecord: (
    jointName?: string,
  ) =>
    requestJson<CalibrationApiResponse>(
      jointName
        ? `/joint-record?joint_name=${encodeURIComponent(jointName)}`
        : '/joint-record',
    ),

  event: () =>
    requestJson<CalibrationApiResponse>(
      '/event',
    ),

  supervisor: () =>
    requestJson<CalibrationApiResponse>(
      '/supervisor',
    ),

  diagnostics: () =>
    requestJson<CalibrationApiResponse>(
      '/diagnostics',
    ),

  startSession: (
    payload: StartCalibrationSessionRequest,
  ) =>
    post<CalibrationApiResponse>(
      '/session/start',
      payload,
    ),

  endSession: (
    payload: EndCalibrationSessionRequest,
  ) =>
    post<CalibrationApiResponse>(
      '/session/end',
      payload,
    ),

  applyStep: (
    payload: ApplyCalibrationStepRequest,
  ) =>
    post<CalibrationApiResponse>(
      '/apply-step',
      payload,
    ),

  save: (
    sessionId: string,
  ) =>
    post<CalibrationApiResponse>(
      '/save',
      {
        session_id: sessionId,
      },
    ),

  backup: (
    sessionId: string,
    label = '',
  ) =>
    post<CalibrationApiResponse>(
      '/backup',
      {
        session_id: sessionId,
        label,
      },
    ),

  restore: (
    sessionId: string,
    backupPath: string,
    createRollbackPoint = true,
  ) =>
    post<CalibrationApiResponse>(
      '/restore',
      {
        session_id: sessionId,
        backup_path: backupPath,
        create_rollback_point:
          createRollbackPoint,
      },
    ),

  rollback: (
    sessionId: string,
  ) =>
    post<CalibrationApiResponse>(
      '/rollback',
      {
        session_id: sessionId,
      },
    ),

  resetJoint: (
    sessionId: string,
    jointName: string,
    confirmReset: boolean,
  ) =>
    post<CalibrationApiResponse>(
      '/reset-joint',
      {
        session_id: sessionId,
        joint_name: jointName,
        confirm_reset: confirmReset,
      },
    ),
};
