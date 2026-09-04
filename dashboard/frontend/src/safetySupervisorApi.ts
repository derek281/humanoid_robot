export type SafetyReadinessState =
  | "READY"
  | "BUSY"
  | "RECOVERY_ONLY"
  | "BLOCKED";


export interface SafetyEventChange {
  previous: unknown;
  current: unknown;
}


export interface SafetyEvent {
  sequence: number;
  timestamp: string;
  event_type: string;
  source: string;

  changes: Record<
    string,
    SafetyEventChange
  >;

  state: Record<
    string,
    unknown
  >;

  physical_output: false;
}


export interface SafetyEventHistory {
  count: number;
  returned: number;
  max_entries: number;
  latest_sequence: number;
  events: SafetyEvent[];
  physical_output: false;
  warning: string;
}


export interface SoftwareFault {
  severity:
    | "OK"
    | "WARN"
    | "ERROR"
    | "CRITICAL";

  code: string | null;
  message: string | null;
}


export interface CanonicalSoftwareSafety {
  software_stop_active: boolean;
  watchdog_ok: boolean;
  fall_detected: boolean;
  fault: SoftwareFault;
  operational_allowed: boolean;
}


export interface CanonicalPhysicalSafety {
  feedback_available: boolean;
  validated: boolean;

  estop_asserted:
    | boolean
    | null;

  estop_latched:
    | boolean
    | null;

  estop_reset_permitted:
    | boolean
    | null;

  motor_enable_feedback:
    | boolean
    | null;

  motor_safety_gate_closed:
    | boolean
    | null;
}


export interface SafetySummary {
  state: string;
  software_safe: boolean;

  physical_safe:
    | boolean
    | null;

  overall_safe:
    | boolean
    | null;
}


export interface CanonicalSafetyState {
  mode: string;
  physical_output: false;
  robot_mode: string;

  software:
    CanonicalSoftwareSafety;

  physical:
    CanonicalPhysicalSafety;

  summary:
    SafetySummary;

  dashboard_authority: {
    can_clear_physical_estop:
      false;

    can_override_motor_safety_gate:
      false;

    can_reset_physical_estop_latch:
      false;

    can_force_motor_enable:
      false;
  };

  transition_count: number;

  [key: string]:
    unknown;
}


export interface PhysicalEstopStatus {
  physical: {
    feedback_available: boolean;
    validated: boolean;

    estop_asserted:
      | boolean
      | null;

    estop_latched:
      | boolean
      | null;

    estop_reset_permitted:
      | boolean
      | null;

    motor_enable_feedback:
      | boolean
      | null;

    motor_safety_gate_closed:
      | boolean
      | null;
  };

  source: {
    layer: string;
    interface: string;
    connection: string;
    transport: string;
    feedback_available: boolean;
    validated: boolean;
    last_update: string | null;
  };

  dashboard_authority: {
    can_clear_physical_estop:
      false;

    can_reset_physical_estop_latch:
      false;

    can_force_motor_enable:
      false;

    can_override_motor_safety_gate:
      false;
  };

  [key: string]:
    unknown;
}


export interface MotionOwnershipStatus {
  robot_mode: string;

  active_owners: string[];

  active_count: number;

  expected_owner_for_mode:
    string
    | null;

  exclusive: boolean;

  owner_matches_mode:
    boolean;

  fault_estop_owner_free:
    boolean;

  invariant_ok:
    boolean;

  reason: string;

  physical_output:
    false;

  [key: string]:
    unknown;
}


export interface SafetyReadiness {
  state:
    SafetyReadinessState;

  robot_mode:
    string;

  hard_blockers:
    string[];

  recovery_conditions:
    string[];

  software_stop_active:
    boolean;

  watchdog_ok:
    boolean;

  fall_detected:
    boolean;

  fault:
    SoftwareFault;

  motion_ownership_healthy:
    boolean;

  active_motion_owner_count:
    number;

  active_motion_owners:
    string[];

  new_motion_recommended:
    boolean;

  velocity_recovery_path_available:
    boolean;

  physical_ready:
    boolean
    | null;

  physical_estop_asserted:
    boolean
    | null;

  physical_estop_latched:
    boolean
    | null;

  physical_estop_validated:
    boolean
    | null;

  physical_estop_clear_authority:
    false;

  physical_estop_reset_authority:
    false;

  physical_output:
    false;
}


export interface SafetySupervisorSnapshot {
  schema_version:
    "dashboard.safety.supervisor.v1";

  timestamp:
    string;

  mode:
    "simulation";

  physical_output:
    false;

  robot_mode: {
    mode: string;

    [key: string]:
      unknown;
  };

  safety:
    CanonicalSafetyState;

  physical_estop:
    PhysicalEstopStatus;

  motion_ownership:
    MotionOwnershipStatus;

  motion_ownership_guard:
    Record<
      string,
      unknown
    >;

  readiness:
    SafetyReadiness;

  event_history:
    SafetyEventHistory;

  consistency_checks:
    Record<
      string,
      boolean
    >;

  snapshot_consistent:
    boolean;

  warning:
    string;

  watchdog_sync?: {
    accepted?: boolean;
    watchdog_ok?: boolean;
    reason?: string;

    [key: string]:
      unknown;
  };
}


const API_BASE = (
  import.meta.env.VITE_API_BASE
  ?? ""
).replace(
  /\/$/,
  "",
);


async function requestJson<T>(
  path: string,
  signal?: AbortSignal,
): Promise<T> {

  const response = await fetch(
    `${API_BASE}${path}`,
    {
      method: "GET",
      signal,
      headers: {
        Accept:
          "application/json",
      },
    },
  );


  if (!response.ok) {

    throw new Error(
      `${path} returned HTTP ${response.status}`,
    );
  }


  return (
    await response.json()
  ) as T;
}


export function fetchSafetySupervisor(
  signal?: AbortSignal,
): Promise<SafetySupervisorSnapshot> {

  return requestJson<
    SafetySupervisorSnapshot
  >(
    "/api/safety/supervisor",
    signal,
  );
}


export function fetchSafetyEvents(
  limit = 50,
  signal?: AbortSignal,
): Promise<SafetyEventHistory> {

  const bounded = Math.max(
    1,
    Math.min(
      256,
      Math.trunc(limit),
    ),
  );


  return requestJson<
    SafetyEventHistory
  >(
    `/api/safety/events?limit=${bounded}`,
    signal,
  );
}


export interface SafetyRecoveryAuthorization {
  allowed: boolean;
  reason: string;
  blockers: string[];

  post_recovery_conditions:
    string[];

  robot_mode: string;

  software_fault: {
    severity: string;
    code: string | null;
    message: string | null;
  };

  software_stop_active:
    boolean;

  watchdog_ok:
    boolean;

  fall_detected:
    boolean;

  motion_ownership_healthy:
    boolean;

  active_motion_owner_count:
    number;

  active_motion_owners:
    string[];

  physical_estop_asserted:
    boolean
    | null;

  physical_estop_latched:
    boolean
    | null;

  physical_estop_clear_authority:
    false;

  physical_estop_reset_authority:
    false;

  physical_output:
    false;
}


export interface SafetyRecoveryResponse {
  mode: string;
  physical_output: false;

  authorization:
    SafetyRecoveryAuthorization;

  guard:
    Record<
      string,
      unknown
    >;

  warning:
    string;
}


async function postJson<T>(
  path: string,
  signal?: AbortSignal,
): Promise<T> {

  const response = await fetch(
    `${API_BASE}${path}`,
    {
      method: "POST",
      signal,
      headers: {
        Accept:
          "application/json",
      },
    },
  );


  const body =
    await response.json();


  if (!response.ok) {

    throw new Error(
      (
        body?.detail?.reason
        ??
        body?.detail
        ??
        `${path} returned HTTP ${response.status}`
      ).toString(),
    );
  }


  return body as T;
}


export function fetchSafetyRecoveryAuthorization(
  signal?: AbortSignal,
): Promise<SafetyRecoveryResponse> {

  return requestJson<
    SafetyRecoveryResponse
  >(
    "/api/safety/recovery-authorization",
    signal,
  );
}


export function sendSoftwareStop(
  signal?: AbortSignal,
): Promise<
  Record<string, unknown>
> {

  return postJson<
    Record<string, unknown>
  >(
    "/api/commands/stop",
    signal,
  );
}


export function clearSimulationSoftwareFault(
  signal?: AbortSignal,
): Promise<
  Record<string, unknown>
> {

  return postJson<
    Record<string, unknown>
  >(
    "/api/safety/simulation/fault/clear",
    signal,
  );
}
