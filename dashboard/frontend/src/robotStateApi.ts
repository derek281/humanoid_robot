const API_BASE =
  import.meta.env.VITE_API_BASE
  ??
  "http://localhost:8000";


export type RobotContactState = {
  received: boolean;
  fresh: boolean;
  age_sec: number | null;

  support_mode_raw: number | null;
  support_mode_name: string;

  left_contact: boolean | null;
  right_contact: boolean | null;

  left_contact_confidence: number | null;
  right_contact_confidence: number | null;

  synchronized_inputs: boolean;
  estimate_valid: boolean;
  status_message: string;
};


export type RobotFallState = {
  received: boolean;
  fresh: boolean;
  age_sec: number | null;

  state_raw: number | null;
  state_name: string;

  left_contact: boolean | null;
  right_contact: boolean | null;

  floating_base_fresh: boolean;
  contact_fresh: boolean;
  inputs_synchronized: boolean;

  floating_base_valid: boolean;
  contact_valid: boolean;
  estimate_valid: boolean;

  status_message: string;
};


export type RobotFloatingBaseState = {
  received: boolean;
  fresh: boolean;
  age_sec: number | null;

  contact_state_present: boolean;
  support_mode_raw: number | null;

  orientation_valid: boolean;
  linear_velocity_valid: boolean;
  position_valid: boolean;
  height_valid: boolean;
  support_valid: boolean;
  timing_valid: boolean;
  complete_state_valid: boolean;

  status_reason: string;
};


export type RobotStateSnapshot = {
  schema_version: string;

  timestamp_unix?: number;

  online: boolean;

  age_sec: number | null;

  reason?: string;

  observation_only: boolean;
  control_authority: boolean;
  trajectory_gate_authority: boolean;

  contact: RobotContactState | null;
  fall: RobotFallState | null;
  floating_base: RobotFloatingBaseState | null;

  state_estimate_valid: boolean;
};


export async function getRobotState():
  Promise<RobotStateSnapshot> {

  const response =
    await fetch(
      `${API_BASE}/api/robot/state`,
      {
        cache: "no-store",
      }
    );


  if (!response.ok) {

    throw new Error(
      `Robot state HTTP ${response.status}`
    );
  }


  return (
    await response.json()
  ) as RobotStateSnapshot;
}
