import type { MotionAction, Pose, Telemetry } from './types';





export type SafetyStatus = {
  mode: string;
  physical_output: boolean;
  robot_mode: string;

  software: {
    software_stop_active: boolean;
    watchdog_ok: boolean;
    fall_detected: boolean;

    fault: {
      severity: 'OK' | 'WARN' | 'ERROR' | 'CRITICAL';
      code: string | null;
      message: string | null;
    };

    operational_allowed: boolean;
  };

  physical: {
    feedback_available: boolean;
    validated: boolean;

    estop_asserted: boolean | null;
    estop_latched: boolean | null;
    estop_reset_permitted: boolean | null;

    motor_enable_feedback: boolean | null;
    motor_safety_gate_closed: boolean | null;
  };

  summary: {
    state: string;
    software_safe: boolean;
    physical_safe: boolean | null;
    overall_safe: boolean | null;
  };

  dashboard_authority: {
    can_clear_physical_estop: boolean;
    can_override_motor_safety_gate: boolean;
  };

  transition_count: number;
  warning: string;
};

/*
  Static COM / support-polygon prediction for a pose that has not been
  executed. Planar coordinates are in metres, x forward and y left, with
  the origin on the ground under the pelvis.
*/
export type PoseStabilityPreview = {
  ok: true;
  frame: string;
  frame_description: string;
  units: string;
  support_mode: 'DOUBLE' | 'LEFT' | 'RIGHT' | 'FLIGHT';
  left_contact: boolean;
  right_contact: boolean;
  left_foot_polygon: [number, number][];
  right_foot_polygon: [number, number][];
  // Sole samples on the ground, thinned to one per 30 mm cell; empty when lifted.
  left_contact_points: [number, number][];
  right_contact_points: [number, number][];
  support_polygon: [number, number][];
  support_area_m2: number;
  com: { x: number; y: number; height: number };
  com_margin_m: number | null;
  com_nearest_edge_point: [number, number] | null;
  // Region at least minimum_com_margin_m inside the support polygon.
  safe_polygon: [number, number][];
  minimum_com_margin_m: number;
  com_margin_ok: boolean;
  left_foot_clearance_m: number;
  right_foot_clearance_m: number;
  pelvis_height_m: number;
  pelvis_roll_deg: number;
  pelvis_pitch_deg: number;
  total_mass_kg: number;
  zero_assumed_joints: string[];
  contact_height_tolerance_m: number;
  sole_height_tolerance_m: number;
  model: string;
  assumptions: string[];
  warnings: string[];
};

export type PoseStabilityPreviewFailure = {
  ok: false;
  error: string;
};

export type PoseStabilityPreviewResult =
  | PoseStabilityPreview
  | PoseStabilityPreviewFailure;

const configured = import.meta.env.VITE_API_BASE as string | undefined;
const base = configured?.replace(/\/$/, '') ?? '';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${base}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    ...init,
  });
  if (!response.ok) throw new Error(`${response.status} ${await response.text()}`);
  return response.json() as Promise<T>;
}

export const api = {
  safetyStatus: () =>
    request<SafetyStatus>(
      '/api/safety/status',
    ),

  health: () => request<{ ok: boolean; mode: string }>('/api/health'),
  telemetry: () => request<Telemetry>('/api/telemetry'),
  poses: () => request<Pose[]>('/api/motions/poses'),
  actions: () => request<MotionAction[]>('/api/motions/actions'),
  createPose: (pose: Omit<Pose, 'id'>) => request<Pose>('/api/motions/poses', { method: 'POST', body: JSON.stringify(pose) }),
  createAction: (action: Omit<MotionAction, 'id'>) => request<MotionAction>('/api/motions/actions', { method: 'POST', body: JSON.stringify(action) }),
  updatePose: (id: number, pose: Pose) => request<Pose>(`/api/motions/poses/${id}`, { method: 'PUT', body: JSON.stringify(pose) }),
  updateAction: (id: number, action: MotionAction) => request<MotionAction>(`/api/motions/actions/${id}`, { method: 'PUT', body: JSON.stringify(action) }),
  deleteAction: (id: number) =>
    request<{
      ok: boolean;
      deleted_action_id: number;
      deleted_action_name: string;
      poses_deleted: boolean;
    }>(
      `/api/motions/actions/${id}`,
      {
        method: 'DELETE',
      },
    ),

  deletePose: (id: number) =>
    request<{
      ok: boolean;
      deleted_pose_id: number;
      deleted_pose_name: string;
    }>(
      `/api/motions/poses/${id}`,
      {
        method: 'DELETE',
      },
    ),

  validateAction: (id: number) => request<{ valid: boolean; errors: string[] }>(`/api/motions/actions/${id}/validate`, { method: 'POST' }),
  runAction: (id: number) => request<{ accepted: boolean; message: string; physical_output: boolean }>(`/api/motions/actions/${id}/run`, { method: 'POST' }),


  startMotionAction: (
    actionId: number,
  ) =>
    request<{
      ok: boolean;
      accepted: boolean;
      request_id: string;
      reason: string;
      source: string;
      service: string;
      execution_owner: string;
      database_path: string;
      public_action: string;
      authorization_policy: string;
      action_id: number;
      action_name: string;
      step_count: number;
      is_default: boolean;
      is_protected: boolean;
    }>(
      `/api/motions/actions/${actionId}/start`,
      {
        method: 'POST',
      },
    ),

  stopMotionAction: () =>
    request<{
      ok: boolean;
      accepted: boolean;
      reason: string;
      source: string;
      service: string;
      execution_owner: string;
    }>(
      '/api/motions/actions/stop',
      {
        method: 'POST',
      },
    ),

  motionExecutorStatus: () =>
    request<{
      ok: boolean;
      start_service: string;
      stop_service: string;
      start_available: boolean;
      stop_available: boolean;
      database_path: string;
      source: string;
      execution_owner: string;
      direct_action_client: boolean;
      physical_output_owned_by_windevpc: boolean;
    }>(
      '/api/motions/executor/status',
    ),

  positionExecutionState: (requestId?: string) =>
    request<{
      state: { request_id: string; stage: string; reason: string } | null;
      gate: { effective_authorization: boolean; joint_limit_reason: string } | null;
      joint_limits: {
        status_message: string;
        warning_joints: { joint_name: string; position_rad: number }[];
        violation_joints: { joint_name: string; position_rad: number }[];
      } | null;
    }>(`/api/motions/position-execution/state${requestId ? `?request_id=${encodeURIComponent(requestId)}` : ''}`),

  executePositionPose: (payload: {
    request_id?: string;
    pose_id?: number;
    pose_name?: string;
    joint_names: string[];
    positions: number[];
    transition_duration_sec: number;
  }) =>
    request<{
      ok: boolean;
      submitted: boolean;
      request_id: string;
      pose_id: number | null;
      pose_name: string | null;
      joint_count: number;
      transition_duration_sec: number;
      ros_topic: string;
      safety_gate: string;
      controller: string;
      simulation_only: boolean;
      physical_output: boolean;
    }>(
      '/api/motions/position/execute-pose',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),
  executePositionAction: (payload: {
    request_id?: string;
    action_id?: number;
    action_name: string;
    loopable: boolean;
    steps: Array<{
      sequence: number;
      pose_id?: number;
      pose_name: string;
      joint_names: string[];
      positions: number[];
      transition_duration_sec: number;
    }>;
  }) =>
    request<{
      ok: boolean;
      submitted: boolean;
      request_id: string;
      action_id: number | null;
      action_name: string;
      step_count: number;
      joint_count_per_pose: number;
      execution_policy: string;
      ros_topic: string;
      action_executor: string;
      single_pose_safety_gate: string;
      controller: string;
      simulation_only: boolean;
      physical_output: boolean;
    }>(
      '/api/motions/position/execute-action',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),
  cancelPositionAction: (
    requestId: string,
  ) =>
    request(
      '/api/motions/position/cancel-action',
      {
        method: 'POST',

        headers: {
          'Content-Type': 'application/json',
        },

        body: JSON.stringify({
          request_id: requestId,
        }),
      },
    ),

  poseStabilityPreview: (payload: {
    joint_names: string[];
    positions: number[];
  }) =>
    request<PoseStabilityPreview>(
      '/api/motions/pose-stability-preview',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),

  poseStabilityPreviewBatch: (poses: {
    joint_names: string[];
    positions: number[];
  }[]) =>
    request<{
      ok: boolean;
      minimum_com_margin_m: number;
      results: PoseStabilityPreviewResult[];
    }>(
      '/api/motions/pose-stability-preview/batch',
      {
        method: 'POST',
        body: JSON.stringify({ poses }),
      },
    ),

  positionActionExecutionState: () =>
    request<{
      ok: boolean;
      available: boolean;
      state: {
        schema_version: string;
        sequence: number;
        request_id: string;
        action_name: string | null;
        stage: string;
        accepted: boolean;
        reason: string;
        step_index: number | null;
        step_count: number | null;
        pose_id: number | null;
        pose_name: string | null;
        step_request_id: string | null;
        command_joint_count: number;
        execution_policy: string;
        controller: string;
        simulation_only: boolean;
      } | null;
      received_at_unix: number | null;
      age_sec: number | null;
    }>(
      '/api/motions/position-action-execution/state',
    ),

  velocity: (vx: number, vy: number, wz: number, source: string) => request('/api/commands/velocity', { method: 'POST', body: JSON.stringify({ vx, vy, wz, source }) }),
  stop: () => request('/api/commands/stop', { method: 'POST' }),
};

export function telemetryWebSocket(onMessage: (t: Telemetry) => void): WebSocket {
  const apiUrl = configured ? new URL(configured, window.location.href) : new URL(window.location.href);
  const protocol = apiUrl.protocol === 'https:' ? 'wss:' : 'ws:';
  const host = configured ? apiUrl.host : window.location.host;
  const ws = new WebSocket(`${protocol}//${host}/ws/telemetry`);
  ws.onmessage = (event) => onMessage(JSON.parse(event.data) as Telemetry);
  return ws;
}
