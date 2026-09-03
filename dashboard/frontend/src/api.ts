import type { MotionAction, Pose, Telemetry } from './types';


export type CalibrationBackendStatus = {
  mode: string;
  physical_output: boolean;
  state: 'DISABLED' | 'READY' | 'CALIBRATING';
  selected_joint: string | null;
  command_allowed: boolean;
  transition_count: number;
  warning?: string;
};

export type CalibrationTransition = {
  accepted: boolean;
  previous_state: string;
  state: 'DISABLED' | 'READY' | 'CALIBRATING';
  selected_joint: string | null;
  previous_joint?: string | null;
  reason: string;
  physical_output: boolean;
  reset?: {
    accepted: boolean;
    reason: string;
  } | null;
};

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
  health: () => request<{ ok: boolean; mode: string }>('/api/health'),
  telemetry: () => request<Telemetry>('/api/telemetry'),
  poses: () => request<Pose[]>('/api/motions/poses'),
  actions: () => request<MotionAction[]>('/api/motions/actions'),
  createPose: (pose: Omit<Pose, 'id'>) => request<Pose>('/api/motions/poses', { method: 'POST', body: JSON.stringify(pose) }),
  createAction: (action: Omit<MotionAction, 'id'>) => request<MotionAction>('/api/motions/actions', { method: 'POST', body: JSON.stringify(action) }),
  updatePose: (id: number, pose: Pose) => request<Pose>(`/api/motions/poses/${id}`, { method: 'PUT', body: JSON.stringify(pose) }),
  updateAction: (id: number, action: MotionAction) => request<MotionAction>(`/api/motions/actions/${id}`, { method: 'PUT', body: JSON.stringify(action) }),
  validateAction: (id: number) => request<{ valid: boolean; errors: string[] }>(`/api/motions/actions/${id}/validate`, { method: 'POST' }),
  runAction: (id: number) => request<{ accepted: boolean; message: string; physical_output: boolean }>(`/api/motions/actions/${id}/run`, { method: 'POST' }),
  velocity: (vx: number, vy: number, wz: number, source: string) => request('/api/commands/velocity', { method: 'POST', body: JSON.stringify({ vx, vy, wz, source }) }),
  stop: () => request('/api/commands/stop', { method: 'POST' }),
  calibrationStatus: () =>
    request<CalibrationBackendStatus>(
      '/api/calibration/status',
    ),

  calibrationEnter: () =>
    request<CalibrationTransition>(
      '/api/calibration/enter',
      { method: 'POST' },
    ),

  calibrationSelect: (joint: string) =>
    request<CalibrationTransition>(
      `/api/calibration/select/${encodeURIComponent(joint)}`,
      { method: 'POST' },
    ),

  calibrationExit: () =>
    request<CalibrationTransition>(
      '/api/calibration/exit',
      { method: 'POST' },
    ),

  calibrationCommand: (command: { joint: string; q_des: number; kp: number; kd: number; tau_ff: number }) => request('/api/calibration/command', { method: 'POST', body: JSON.stringify(command) }),
};

export function telemetryWebSocket(onMessage: (t: Telemetry) => void): WebSocket {
  const apiUrl = configured ? new URL(configured, window.location.href) : new URL(window.location.href);
  const protocol = apiUrl.protocol === 'https:' ? 'wss:' : 'ws:';
  const host = configured ? apiUrl.host : window.location.host;
  const ws = new WebSocket(`${protocol}//${host}/ws/telemetry`);
  ws.onmessage = (event) => onMessage(JSON.parse(event.data) as Telemetry);
  return ws;
}
